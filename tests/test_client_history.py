import unittest, types
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
import test_core as core
from dodena_zyxel.client_history import ClientHistory, counts, details, publish, EVENT

MAC='aa:bb:cc:dd:ee:ff'
NEW='11:22:33:44:55:66'
NOW=datetime(2026,11,29,12,tzinfo=timezone.utc)
ns=types.SimpleNamespace

def observations(sample, *macs):
    return {mac:[(ns(sample=sample),{})] for mac in macs}

class HistoryTest(unittest.TestCase):
    def test_baseline_partial_new_roaming(self):
        h=ClientHistory()
        self.assertEqual(h.observe(observations(10,MAC),False,10,NOW),[])
        self.assertFalse(h.baseline)
        self.assertEqual(h.observe(observations(20,MAC),True,20,NOW+timedelta(seconds=10)),[])
        self.assertTrue(h.baseline)
        self.assertTrue(h.records[MAC]['known'])
        self.assertEqual(h.observe(observations(30,MAC,NEW),True,30,NOW+timedelta(seconds=20)),[NEW])
        self.assertFalse(h.records[NEW]['known'])
        self.assertEqual(h.observe(observations(30,NEW),False,40,NOW+timedelta(seconds=30)),[])
        self.assertEqual(h.records[NEW]['last_seen'],(NOW+timedelta(seconds=20)).isoformat())
        self.assertEqual(h.observe({},False,50,NOW+timedelta(seconds=40)),[])
        self.assertEqual(h.observe(observations(60,NEW),True,60,NOW+timedelta(seconds=50)),[])
        self.assertEqual(h.records[NEW]['first_seen'],(NOW+timedelta(seconds=20)).isoformat())
        self.assertEqual(h.records[NEW]['last_seen'],(NOW+timedelta(seconds=50)).isoformat())
    def test_persist_and_classify(self):
        import json
        h=ClientHistory(); h.observe(observations(10,MAC),True,10,NOW)
        h.observe(observations(20,NEW),True,20,NOW)
        self.assertFalse(h.set_known('absent',True)); self.assertTrue(h.set_known(NEW,True))
        data=json.loads(json.dumps(h.data()))
        restored=ClientHistory(); restored.records=data['records']; restored.baseline=data['baseline']
        self.assertEqual(restored.observe(observations(1,NEW),True,1,NOW+timedelta(days=1)),[])
        hub=ns(history=restored)
        self.assertEqual(counts(hub,[MAC,NEW],True)['known_clients'],2)
        self.assertIsNone(counts(hub,[MAC],False)['known_clients'])
        self.assertTrue(restored.set_known(NEW,False))
        self.assertEqual(counts(hub,[NEW],True)['unknown_clients'],1)
        self.assertEqual(restored.observe(observations(2,NEW),True,2,NOW+timedelta(days=1)),[])
        self.assertIsNone(details(hub,'missing')['first_seen'])
    def test_event_payload_once(self):
        events=[]; h=ClientHistory(); h.baseline=True
        hub=ns(history=h,complete=True,clients={NEW:{'station':{'SSID':'test','IPv4':'192.168.1.2'},'ap':'EG'}},names={NEW:'Phone'})
        hass=ns(bus=ns(async_fire=lambda *a:events.append(a)))
        publish(hass,hub,observations(1,NEW),1); publish(hass,hub,observations(2,NEW),2)
        self.assertEqual(len(events),1); self.assertEqual(events[0][0],EVENT)
        self.assertEqual(events[0][1]['name'],'Phone'); self.assertFalse(events[0][1]['known'])
    def test_save_does_not_starve(self):
        h=ClientHistory(); callbacks=[]
        h.store=ns(async_delay_save=lambda cb,delay:callbacks.append(cb))
        h.observe(observations(10,MAC),True,10,NOW)
        h.observe(observations(20,NEW),True,20,NOW)
        self.assertEqual(len(callbacks),1); self.assertIn(NEW,callbacks[0]()['records'])
        h.observe(observations(30,NEW),True,30,NOW)
        self.assertEqual(len(callbacks),2)

class StorageTest(unittest.IsolatedAsyncioTestCase):
    async def test_store_lifecycle(self):
        persisted={'baseline':False,'records':{}}
        class Store:
            def __init__(self,*args): pass
            async def async_load(self): return persisted.copy()
            def async_delay_save(self,*args): pass
            async def async_save(self,data): persisted.update(data)
        core.module('homeassistant.helpers.storage',Store=Store)
        h=ClientHistory(); await h.load(None,[MAC])
        self.assertTrue(h.records[MAC]['known']); self.assertIsNone(h.records[MAC]['first_seen'])
        h.observe(observations(1,MAC),True,1,NOW)
        h.observe(observations(2,NEW),True,2,NOW)
        await h.close()
        restored=ClientHistory(); await restored.load(None,[NEW])
        self.assertFalse(restored.records[NEW]['known'])
        self.assertEqual(restored.observe(observations(1,NEW),True,1,NOW),[])
        await restored.close()
