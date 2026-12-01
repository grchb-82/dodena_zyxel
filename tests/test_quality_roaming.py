import unittest
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace as NS
import test_core
from dodena_zyxel.wifi_quality import QualityMonitor, grade, signal, snapshot, details
from dodena_zyxel.roaming_history import RoamingHistory, recent

MAC='aa:bb:cc:dd:ee:ff'
WALL=datetime(2026,11,29,tzinfo=timezone.utc)

def ap(name, sample): return NS(entry=NS(entry_id=name,title=name),sample=sample)
def station(rssi=-80): return {'RSSI dBm':rssi,'SSID':'test'}

class QualityTests(unittest.TestCase):
    def test_boundaries(self):
        self.assertEqual([grade(x) for x in [-50,-51,-67,-68,-75,-76,-85,-86]],['excellent','good','good','fair','fair','poor','poor','critical'])
        for x in [None,'bad',float('nan'),float('inf'),0,1,-128]: self.assertIsNone(signal(station(x)))
    def test_fresh_samples_only(self):
        q=QualityMonitor(); a=ap('a',0); h=NS(quality=q,clients={MAC:{'observed':True,'state':True}})
        for t in range(0,301,30):
            a.sample=t; q.observe(h,{MAC:[(a,station())]})
        self.assertTrue(details(h,MAC)['persistently_weak']);self.assertEqual(snapshot(h,True)['weak_clients'],1)
        for _ in range(10): q.observe(h,{MAC:[(a,station(-90))]})
        self.assertEqual(details(h,MAC)['weak_seconds'],300)
        self.assertIsNone(snapshot(h,False)['weak_clients'])
        a.sample=330;q.observe(h,{MAC:[(a,station(-60))]});self.assertFalse(details(h,MAC)['persistently_weak'])
    def test_gap_ambiguity_and_ap_change(self):
        q=QualityMonitor();h=NS(quality=q);a=ap('a',0);b=ap('b',30)
        q.observe(h,{MAC:[(a,station())]});a.sample=120;q.observe(h,{MAC:[(a,station())]});self.assertEqual(details(h,MAC)['weak_seconds'],0)
        q.observe(h,{MAC:[(a,station()),(b,station())]});self.assertIsNone(details(h,MAC)['quality'])
        q.observe(h,{MAC:[(b,station())]});self.assertEqual(details(h,MAC)['weak_seconds'],0)
        q.observe(h,{});self.assertIsNone(details(h,MAC)['quality'])

class RoamTests(unittest.TestCase):
    def test_overlap_fresh_source_and_no_duplicates(self):
        r=RoamingHistory();a=ap('a',100);b=ap('b',100);h=NS(complete=True,aps={'a':a,'b':b},roam_history=r)
        r.observe(h,{MAC:[(a,station())]},WALL)
        b.sample=130;r.observe(h,{MAC:[(a,station()),(b,station())]},WALL)
        r.observe(h,{MAC:[(b,station())]},WALL);self.assertEqual(len(r.events),0)
        a.sample=130;r.observe(h,{MAC:[(b,station())]},WALL);self.assertEqual(len(r.events),1)
        r.observe(h,{MAC:[(b,station())]},WALL);self.assertEqual(len(r.events),1)
        self.assertEqual(recent(h,MAC)[0]['from_ap'],'a');self.assertEqual(recent(h,MAC)[0]['to_ap'],'b')
    def test_no_roam_after_outage_absence_or_restart(self):
        r=RoamingHistory();a=ap('a',100);b=ap('b',130);h=NS(complete=True,aps={'a':a,'b':b})
        r.observe(h,{MAC:[(a,station())]},WALL);h.complete=False;r.observe(h,{},WALL);h.complete=True;a.sample=130
        r.observe(h,{MAC:[(b,station())]},WALL);self.assertFalse(r.events)
        r.observe(h,{},WALL);b.sample=160;a.sample=160;r.observe(h,{MAC:[(a,station())]},WALL);self.assertFalse(r.events)
        self.assertFalse(RoamingHistory().previous)
    def test_retention_and_serialization(self):
        r=RoamingHistory();r.events=[{'time':(WALL-timedelta(days=31)).isoformat(),'mac':MAC}]+[{'time':WALL.isoformat(),'mac':MAC} for _ in range(1002)]
        self.assertTrue(r.prune(WALL));self.assertEqual(len(r.events),1000);self.assertEqual(r.truncated_at,WALL.isoformat());self.assertEqual(len(r.save_data()['events']),1000)

class IntegrationTests(unittest.TestCase):
    def test_hub_updates_publish_new_data(self):
        from unittest.mock import patch
        from dodena_zyxel.network import dashboard_data
        h=test_core.hubmod.Hub();h.quality=QualityMonitor();h.roam_history=RoamingHistory()
        a,b=ap('a',100),ap('b',100)
        for x in (a,b):
            x.entry.disabled_by=None;x.entry.unique_id=x.entry.entry_id;x.last_update_success=True
            x.data={'clients_valid':True,'clients':[],'eth_rx_rate':0,'eth_tx_rate':0}
        a.data['clients']=[dict(station(),MAC=MAC,Band='5GHz')];h.aps={'a':a,'b':b}
        hass=NS(config_entries=NS(async_entries=lambda _:[a.entry,b.entry]))
        with patch('dodena_zyxel.client_manager.time.monotonic',return_value=100):h.update(hass)
        self.assertEqual(details(h,MAC)['quality'],'poor')
        a.data['clients']=[];b.data['clients']=[dict(station(-60),MAC=MAC,Band='5GHz')];a.sample=b.sample=130
        with patch('dodena_zyxel.client_manager.time.monotonic',return_value=130):h.update(hass);d=dashboard_data(h)
        self.assertEqual(d['roaming'],1);self.assertEqual(d['roaming_24h'],1);self.assertEqual(d['client_list'][0]['quality'],'good')
        self.assertEqual(d['client_list'][0]['roaming_history'][0]['to_ap'],'b')
        self.assertEqual(d['weak_clients'],0)
        a.last_update_success=False
        with patch('dodena_zyxel.client_manager.time.monotonic',return_value=140):h.update(hass)
        self.assertIsNone(details(h,MAC)['quality']);self.assertIsNone(snapshot(h,False)['weak_clients'])

class StorageTests(unittest.IsolatedAsyncioTestCase):
    async def test_save_reload_and_bounded_timer(self):
        from unittest.mock import patch
        import copy
        from dodena_zyxel.roaming_history import snapshot as roam_snapshot
        saved={}; callbacks=[]
        class Store:
            def __init__(self,*args):pass
            async def async_load(self):return copy.deepcopy(saved)
            def async_delay_save(self, callback, delay):callbacks.append((callback,delay))
            async def async_save(self,data):saved.update(copy.deepcopy(data))
        test_core.module('homeassistant.helpers.storage',Store=Store)
        r=RoamingHistory();await r.load(None)
        stamp=datetime.now(timezone.utc).isoformat()
        r.events=[{'mac':MAC,'time':stamp,'from_ap':'a','to_ap':'b'}]
        r.save_later();r.save_later();self.assertEqual(len(callbacks),1)
        await r.close();other=RoamingHistory();await other.load(None)
        self.assertEqual(other.events,r.events);self.assertFalse(other.previous)
        self.assertEqual(roam_snapshot(NS(roam_history=other))['roaming_24h'],1)
        other.truncated_at=stamp;self.assertIsNone(roam_snapshot(NS(roam_history=other))['roaming_24h'])
