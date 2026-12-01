import asyncio
import importlib
import types
import unittest
from unittest.mock import patch
import test_core as core
from dodena_zyxel.sensor_definitions import specs, NETWORK_SPECS
from dodena_zyxel.formatters import FORMATTED_UNITS


class SensorContractTest(unittest.TestCase):
    def test_new_ids_and_raw_values(self):
        # Lightweight HA stubs: this tests our metadata and setup paths, not HA itself.
        ns = types.SimpleNamespace
        class CoordinatorEntity:
            def __init__(self, ap): self.coordinator = ap
            @property
            def available(self): return self.coordinator.last_update_success
        class SensorEntity: pass
        core.module('homeassistant.components.sensor', SensorEntity=SensorEntity,
                    SensorStateClass=ns(TOTAL_INCREASING='total_increasing', MEASUREMENT='measurement'),
                    SensorDeviceClass=ns(TIMESTAMP='timestamp'))
        core.module('homeassistant.const', EntityCategory=ns(DIAGNOSTIC='diagnostic'))
        coordinator = core.sys.modules['homeassistant.helpers.update_coordinator']
        dispatcher = core.sys.modules['homeassistant.helpers.dispatcher']
        with patch.object(coordinator, 'CoordinatorEntity', CoordinatorEntity, create=True), \
             patch.object(dispatcher, 'async_dispatcher_connect', lambda *a:None, create=True):
            sensor = importlib.import_module('dodena_zyxel.sensor')
            ap = ns(entry=ns(unique_id='serial', title='AP'), last_update_success=True,
                    data={'uptime':4*604800+5*86400+14*3600+56*60,
                          'eth_tx_bytes':35124762402,'eth_tx_rate':0.01,
                          'eth_rx_rate':0.81,'eth_speed':1000,'model':'NWA50AX'})
            hub = ns(aps={'a':ap},clients={},complete=True,configured_count=1,roaming=0)
            hass = ns(data={'dodena_zyxel':hub},config=ns(language='de'))
            added=[]
            asyncio.run(sensor.async_setup_entry(hass,ns(data={},entry_id='a'),added.extend))
            by_id={e._attr_unique_id:e for e in added}
            self.assertEqual(len(by_id),len(added))
            expected_raw={f'serial_{s[0]}' for s in specs()}|{'serial_associated_clients'}
            expected_compact={f'serial_{s[0]}_compact' for s in specs() if s[2] in FORMATTED_UNITS}
            self.assertEqual(set(by_id),expected_raw|expected_compact)
            for key, value, formatted in [('uptime',ap.data['uptime'],'4w5d14h'),('eth_tx_bytes',35124762402,'35,12 GB'),('eth_tx_rate',0.01,'10 kbit/s'),('eth_speed',1000,'1 Gbit/s')]:
                raw=by_id['serial_'+key]; compact=by_id['serial_'+key+'_compact']; compact.hass=hass
                self.assertEqual(raw.native_value,value)
                self.assertEqual(raw._attr_entity_category,'diagnostic')
                self.assertEqual(compact.native_value,formatted)
                self.assertIsNone(getattr(compact,'_attr_native_unit_of_measurement',None))
                self.assertIsNone(getattr(compact,'_attr_state_class',None))
                self.assertIsNone(getattr(compact,'_attr_entity_category',None))
            self.assertEqual(by_id['serial_eth_tx_bytes']._attr_state_class,'total_increasing')
            self.assertEqual(by_id['serial_eth_tx_bytes']._attr_native_unit_of_measurement,'B')
            self.assertEqual(by_id['serial_eth_tx_rate']._attr_native_unit_of_measurement,'Mbit/s')
            ap.last_update_success=False
            self.assertFalse(by_id['serial_uptime_compact'].available)
            ap.last_update_success=True
            added.clear()
            asyncio.run(sensor.async_setup_entry(hass,ns(data={'central':True}),added.extend))
            by_id={e._attr_unique_id:e for e in added}
            from dodena_zyxel.name_diagnostics import SPECS as NAME_SPECS
            self.assertEqual(set(by_id),{f'network_{s[0]}' for s in NETWORK_SPECS}|{f'network_{s[0]}_compact' for s in NETWORK_SPECS if s[2] in FORMATTED_UNITS}|{f'network_{s[0]}' for s in NAME_SPECS})
            self.assertEqual(by_id['network_dns_last_lookup']._attr_device_class,'timestamp')
            self.assertEqual(by_id['network_dns_success'].native_value,0)
            self.assertEqual(by_id['network_dns_success']._attr_entity_category,'diagnostic')
            compact=by_id['network_rx_compact']; compact.hass=hass
            self.assertEqual(compact.native_value,'810 kbit/s')
            ap.last_update_success=False
            self.assertIsNone(compact.native_value)
            self.assertIsNone(by_id['network_rx'].native_value)
