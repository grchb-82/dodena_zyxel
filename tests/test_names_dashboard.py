import asyncio
import types
import unittest
from unittest.mock import patch
import test_core as core
from dodena_zyxel.name_resolver import NameResolver, registry_names, clean, mac_key
from dodena_zyxel.network import dashboard_data

ns=types.SimpleNamespace
MAC='aa:bb:cc:dd:ee:ff'

class NamesTest(unittest.IsolatedAsyncioTestCase):
    def test_registry_priority(self):
        self.assertEqual(mac_key('AA-BB-CC-DD-EE-FF'),MAC)
        self.assertIsNone(clean('WLAN '+MAC))
        self.assertIsNone(clean('192.168.1.2'))
        def device(owner,name,user=None):
            return ns(config_entry_id=owner,name=name,name_by_user=user,connections={('mac',MAC)},identifiers=set())
        devices={'a':device('ap','Old DNS name'),'b':device('foreign','Known phone')}
        entities={'t':ns(entity_id='device_tracker.phone',unique_id=MAC,platform='router',name=None,original_name='Router phone')}
        hass=ns(config_entries=ns(async_entries=lambda _: [ns(entry_id='ap')]))
        dr=core.module('homeassistant.helpers.device_registry',async_get=lambda _:ns(devices=devices))
        er=core.sys.modules['homeassistant.helpers.entity_registry']
        with patch.object(er,'async_get',lambda _:ns(entities=entities),create=True):
            self.assertEqual(registry_names(hass)[MAC],'Known phone')
            entities['t'].name='My phone'
            self.assertEqual(registry_names(hass)[MAC],'My phone')
            devices['a'].name_by_user='Custom device'
            self.assertEqual(registry_names(hass)[MAC],'Custom device')
            devices.pop('b'); devices['a'].name_by_user=None; entities.clear()
            self.assertNotIn(MAC,registry_names(hass))
    async def test_dns_cache_and_address_change(self):
        resolver=NameResolver(); hub=ns(clients={MAC:{'observed':True,'station':{'IPv4':'192.168.1.2'}}})
        async def execute(fn,ip): return 'phone.local' if ip.endswith('.2') else None
        hass=ns(async_create_task=asyncio.create_task,async_add_executor_job=execute)
        with patch('dodena_zyxel.name_resolver.registry_names',return_value={}):
            resolver.refresh(hass,hub); await resolver.task; resolver.refresh(hass,hub)
            self.assertEqual(hub.names[MAC],'phone.local')
            hub.clients[MAC]['station']['IPv4']='192.168.1.3'
            resolver.refresh(hass,hub); self.assertEqual(hub.names[MAC],MAC); await resolver.task
            resolver.refresh(hass,hub); self.assertEqual(hub.names[MAC],MAC)
    def test_dashboard_counts_partial(self):
        import time
        ap=ns(entry=ns(title='EG',unique_id='serial'),last_update_success=True,sample=time.monotonic(),data={'eth_rx_rate':1,'eth_tx_rate':2,'clients_valid':True})
        hub=ns(aps={'a':ap},configured_count=1,complete=True,roaming=0,names={MAC:'Phone'},clients={MAC:{'state':True,'observed':True,'ap_id':'a','ap':'EG','station':{'SSID':'test','Band':'5GHz'}}})
        d=dashboard_data(hub)
        self.assertEqual(d['ssid_bands']['test'],{'total':1,'2.4GHz':0,'5GHz':1,'other':0})
        self.assertEqual(d['client_list'][0]['name'],'Phone'); self.assertEqual(d['access_points'][0]['clients'],1)
        ap.data['clients_valid']=False
        self.assertIsNone(dashboard_data(hub)['access_points'][0]['clients'])
        hub.complete=False; hub.configured_count=2
        d=dashboard_data(hub); self.assertIsNone(d['clients']); self.assertIsNone(d['rx']); self.assertFalse(d['complete'])
