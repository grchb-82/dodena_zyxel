import unittest, types, sys, importlib, json, pathlib, asyncio
from unittest.mock import patch
ROOT=pathlib.Path(__file__).resolve().parents[1]
# Test pure functions and hub logic without a running HA instance.
def module(name, **attrs):
    m=types.ModuleType(name); m.__dict__.update(attrs); sys.modules[name]=m; return m
module('asyncssh')
module('homeassistant'); module('homeassistant.helpers'); module('homeassistant.core',callback=lambda f:f)
module('homeassistant.helpers.update_coordinator',DataUpdateCoordinator=object,UpdateFailed=RuntimeError)
module('homeassistant.helpers.dispatcher',async_dispatcher_send=lambda *args:None)
module('homeassistant.helpers.entity_registry')
pkg=module('dodena_zyxel',__path__=[str(ROOT/'custom_components/dodena_zyxel')])
parser=importlib.import_module('dodena_zyxel.parser'); ssh=importlib.import_module('dodena_zyxel.ssh')
spec=importlib.util.spec_from_file_location('dodena_zyxel',ROOT/'custom_components/dodena_zyxel/__init__.py',submodule_search_locations=pkg.__path__); hubmod=importlib.util.module_from_spec(spec); spec.loader.exec_module(hubmod)
client_manager=importlib.import_module('dodena_zyxel.client_manager')
class Tests(unittest.TestCase):
    def test_real_report(self):
        path=pathlib.Path('/mnt/data/dodena_zyxel_diag_v0_1_1.json')
        if not path.exists(): self.skipTest('Private source report not shipped')
        raw={k:v['output'] for k,v in json.loads(path.read_text())['access_points'][0]['commands'].items()}
        d=parser.parse(raw)
        self.assertTrue(parser.valid_clients(d)); self.assertEqual(len(d['clients']),5)
        self.assertEqual(d['cpu'],2); self.assertEqual(d['ram'],69); self.assertEqual(d['uptime'],34*86400+9*3600+34*60+45)
        self.assertEqual(d['eth_speed'],1000); self.assertEqual(d['eth_tx_bytes'],35025558974); self.assertAlmostEqual(d['eth_rx_rate'],85046*8/1e6)
        self.assertEqual(d['w1_load'],84); self.assertEqual(d['w2_channel'],36); self.assertTrue(d['cloud']); self.assertTrue(d['ntp'])
        d['w2_clients']=2; self.assertFalse(parser.valid_clients(d))
    def test_roaming_and_failure(self):
        hub=hubmod.Hub(); mac='aa:bb:cc:dd:ee:ff'
        def ap(name, clients): return types.SimpleNamespace(entry=types.SimpleNamespace(title=name,entry_id=name,disabled_by=None),last_update_success=True,sample=100,data={'clients_valid':True,'clients':clients})
        a=ap('a',[{'MAC':mac,'RSSI dBm':'-70'}]); b=ap('b',[]); hub.aps={'a':a,'b':b}
        hass=types.SimpleNamespace(config_entries=types.SimpleNamespace(async_entries=lambda _: [a.entry,b.entry]))
        def tick(t):
            a.sample=b.sample=t
            with patch.object(client_manager.time,'monotonic',return_value=t): hub.update(hass)
        tick(100); self.assertTrue(hub.clients[mac]['state']); a.data['clients']=[]; b.data['clients']=[{'MAC':mac,'RSSI dBm':'-60'}]
        tick(130); self.assertEqual(hub.clients[mac]['ap'],'b'); self.assertEqual(len(hub.clients),1)
        b.last_update_success=False; tick(160); self.assertIsNone(hub.clients[mac]['state'])
        b.last_update_success=True; b.data['clients']=[]; tick(190); self.assertIsNone(hub.clients[mac]['state']); tick(280); self.assertIsNone(hub.clients[mac]['state']); tick(310); self.assertFalse(hub.clients[mac]['state'])
    def test_pagination(self):
        chunks=iter(['data\r\n--Mo','re--','\r\nmore data\r\nRouter> ']); writes=[]
        async def read(n):return next(chunks,'')
        async def drain():pass
        proc=types.SimpleNamespace(stdout=types.SimpleNamespace(read=read),stdin=types.SimpleNamespace(write=writes.append,drain=drain))
        result=asyncio.run(ssh.read_prompt(proc)); self.assertIn('more data',result); self.assertEqual(writes,[' '])
if __name__=='__main__':unittest.main()
