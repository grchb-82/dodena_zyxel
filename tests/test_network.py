import unittest, types, importlib
from unittest.mock import patch
import test_core as core
network=importlib.import_module('dodena_zyxel.network')
class NetworkTest(unittest.TestCase):
    def test_aggregate(self):
        hub=core.hubmod.Hub(); mac='aa:bb:cc:dd:ee:ff'
        def ap(n,signal):
            return types.SimpleNamespace(entry=types.SimpleNamespace(title=n,entry_id=n,disabled_by=None),last_update_success=True,sample=100,data={'clients_valid':True,'clients':[{'MAC':mac,'RSSI dBm':signal,'SSID':'example-wifi','Band':'5GHz'}],'eth_rx_rate':2,'eth_tx_rate':3})
        a,b=ap('a','-70'),ap('b','-40'); hub.aps={'a':a,'b':b}
        hass=types.SimpleNamespace(config_entries=types.SimpleNamespace(async_entries=lambda _:[a.entry,b.entry,types.SimpleNamespace(entry_id="central",disabled_by=None,data={"central":True})]))
        with patch.object(core.client_manager.time,'monotonic',return_value=100):
            hub.update(hass); d=network.snapshot(hub)
            self.assertEqual((d['clients'],d['band5'],d['ssid_counts'],d['rx']),(1,1,{'example-wifi':1},4))
            b.data['clients']=[]; hub.update(hass); self.assertEqual(hub.roaming,1)
            b.data['clients']=[{'MAC':mac,'RSSI dBm':'-20','SSID':'example-wifi','Band':'5GHz'}]; hub.update(hass); self.assertEqual(hub.roaming,1)
            a.last_update_success=False; hub.update(hass); d=network.snapshot(hub); self.assertIsNone(d['clients']); self.assertIsNone(d['rx']); self.assertEqual(d['offline'],1)
            hub.aps.pop('a'); hub.update(hass); self.assertEqual(network.snapshot(hub)['aps'],2)
