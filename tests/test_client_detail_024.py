import asyncio
import importlib
import json
import pathlib
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch
import test_core as core
from dodena_zyxel.client_detail_values import values, ipv4
from dodena_zyxel.parser import parse_clients

MAC = 'aa:bb:cc:dd:ee:ff'

class DetailTests(unittest.TestCase):
    def setUp(self):
        self.station = {'MAC': MAC, 'IPv4':'192.0.2.1', 'Slot':'1', 'Band':'2.4GHz', 'SSID':'home', 'Capability':'802.11b/g/n', 'RSSI dBm':'-65', 'Time':'2026/11/29 20:00:00'}
        self.client = {'observed':True,'state':True,'station':self.station,'ap_id':'a','ap':'AP 1','candidates':['AP 1']}
        self.hub = NS(clients={MAC:self.client},aps={'a':NS(data={'w1_channel':8}),'b':NS(data={'w2_channel':44})},names={})

    def test_values(self):
        self.assertEqual(values(self.hub,MAC), {'mac_address':MAC,'signal_strength':-65,'connected_ap':'AP 1','ssid':'home','frequency_band':'2.4GHz','ipv4_address':'192.0.2.1','wifi_standard':'802.11b/g/n','wifi_channel':8,'association_since':'2026/11/29 20:00:00'})

    def test_roaming(self):
        self.client.update(ap_id='b',ap='AP 2',candidates=['AP 2']);self.station.update(Slot='2',Band='5GHz')
        self.assertEqual(values(self.hub,MAC)['wifi_channel'],44)
        self.assertEqual(values(self.hub,MAC)['connected_ap'],'AP 2')

    def test_offline_uncertain_overlap(self):
        for state,observed,candidates in [(False,False,[]),(None,False,[]),(True,False,['AP 1']),(True,True,['AP 1','AP 2'])]:
            self.client.update(state=state,observed=observed,candidates=candidates)
            self.assertEqual(values(self.hub,MAC),{'mac_address':MAC})
        self.assertEqual(values(self.hub,'other'),{'mac_address':'other'})

    def test_invalid_values(self):
        for v in (None,'-',0,'0.0.0.0','ff02::1','224.0.0.1','::1','bad'):
            self.assertIsNone(ipv4(v))
        self.station.update({'RSSI dBm':'nan','IPv4':'-','Slot':'9','SSID':'N/A','Capability':'','Band':'unknown'})
        result=values(self.hub,MAC)
        for k in ('signal_strength','ipv4_address','wifi_channel','ssid','wifi_standard','frequency_band'):
            self.assertIsNone(result[k])

    def test_real_station_data(self):
        path=pathlib.Path('/mnt/data/dodena_zyxel_traffic_diag.json')
        if not path.exists(): self.skipTest('Private report not shipped')
        samples=json.loads(path.read_text())['access_points'][0]['samples']
        for sample in samples:
            stations=parse_clients(sample['commands']['show wireless-hal station info']['output'])
            self.assertEqual(len(stations),21)
            for s in stations:
                self.client['station']=s
                result=values(self.hub,MAC)
                for k in ('signal_strength','ipv4_address','ssid','frequency_band','wifi_standard','association_since'):
                    self.assertIsNotNone(result[k])
                self.assertNotIn('ipv6_address',result)

    def test_entity_contract_and_setup(self):
        # Preserve shared stub modules for regression tests.
        sensor=core.sys.modules.get('homeassistant.components.sensor')
        if not sensor: sensor=core.module('homeassistant.components.sensor',SensorEntity=type('SensorEntity',(),{}),SensorStateClass=NS(TOTAL_INCREASING='total_increasing',MEASUREMENT='measurement'),SensorDeviceClass=NS(DATA_SIZE='data_size',DATA_RATE='data_rate'))
        dispatcher=core.sys.modules['homeassistant.helpers.dispatcher']
        const=core.sys.modules.get('homeassistant.const')
        if not const: const=core.module('homeassistant.const',EntityCategory=NS(DIAGNOSTIC='diagnostic'))
        with patch.object(sensor,'SensorDeviceClass',NS(DATA_SIZE='data_size',DATA_RATE='data_rate'),create=True),patch.object(dispatcher,'async_dispatcher_connect',lambda *a:lambda:None,create=True),patch.object(const,'EntityCategory',NS(DIAGNOSTIC='diagnostic'),create=True):
            mod=importlib.import_module('dodena_zyxel.traffic_sensor')
            dm=importlib.import_module('dodena_zyxel.client_detail_sensor')
            self.hub.traffic=NS(storage=NS(totals={MAC:[123,456]}),device_ids={},values=lambda mac:{'download_total':123,'upstream':0.0001})
            registry=NS(async_get_device_by_identifier=lambda *a:None)
            regmod=NS(async_get=lambda h:registry)
            hass=NS(data={'dodena_zyxel':self.hub},config=NS(language='de'))
            entry=NS(entry_id='central',async_on_unload=lambda fn:None)
            added=[]
            with patch.dict(core.sys.modules,{'homeassistant.helpers.device_registry':regmod}),patch.object(core.sys.modules['homeassistant.helpers'],'device_registry',regmod,create=True):
                asyncio.run(mod.setup(hass,entry,added.extend))
            self.assertEqual(len(added),19)
            by_key={e._attr_unique_id:e for e in added}
            self.assertEqual(len(by_key),19)
            for e in added: self.assertEqual(e.device_info['identifiers'],{mod.identifier(MAC)})
            raw=by_key[f'traffic_{MAC}_download_total'];self.assertEqual(raw.native_value,123);self.assertEqual(raw._attr_native_unit_of_measurement,'B');self.assertEqual(raw._attr_state_class,'total_increasing')
            detail=by_key[f'traffic_{MAC}_signal_strength'];self.assertEqual(detail.native_value,-65);self.assertEqual(detail._attr_state_class,'measurement');self.assertEqual(detail._attr_entity_category,'diagnostic')
            compact=by_key[f'traffic_{MAC}_download_total_compact'];compact.hass=hass;self.assertEqual(compact.native_value,'123 B');self.assertFalse(compact._attr_entity_registry_enabled_default);self.assertIsNone(getattr(compact,'_attr_state_class',None))
            self.client['observed']=False;self.assertFalse(detail.available);self.assertEqual(raw.native_value,123)
