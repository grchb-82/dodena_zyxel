import asyncio, json, pathlib, unittest
from types import SimpleNamespace as NS
from unittest.mock import patch
import test_core as core
from dodena_zyxel.traffic_parser import parse_table, COMMANDS, collect
from dodena_zyxel.traffic_monitor import TrafficMonitor
from dodena_zyxel.traffic_storage import TrafficStorage
from dodena_zyxel.tracker_group import migrate, TRACKER_INFO
MAC='aa:bb:cc:dd:ee:ff'
HEADER='ADDR AID CHAN TXRATE RXRATE RSSI IDLE VLAN TX RX CHMODE IPv4 802.11 features\n'
ROW='AA:BB:CC:DD:EE:FF 32 8 65M 21M -65 0 1 4523201 10265559 802.11b/g/n 192.0.2.1 N/A\n'
class Traffic(unittest.TestCase):
    def setUp(self):
        self.m=TrafficMonitor(); self.h=NS(clients={MAC:{'observed':True,'state':True,'ap_id':'a'}},complete=True)
        self.ap=NS(data={'uptime':100,'eth_uptime':100},poll_seconds=30)
        self.station={'Slot':'1','Time':'t'}
    def sample(self,t,tx,rx,aid=1):
        self.ap.data['traffic_tables']={int(self.station['Slot']):{'time':t,'rows':{MAC:dict(aid=aid,tx=tx,rx=rx,tx_rate=65,rx_rate=21)}}}
        self.m.update(self.h,{MAC:[(self.ap,self.station)]});return self.m.values(MAC)
    def test_table(self):
        row=parse_table(HEADER+ROW+'[DEBUG] missing file\nRouter> ',1)[MAC]
        self.assertEqual((row['tx'],row['rx'],row['tx_rate'],row['rx_rate']),(4523201,10265559,65,21))
        self.assertEqual(parse_table(HEADER,2),{})
    def test_invalid_table(self):
        for text in ['not supported',HEADER+ROW+ROW,HEADER+MAC,HEADER+ROW.replace('4523201','-1')]:
            with self.assertRaises(ValueError):parse_table(text,1)
    def test_real_report(self):
        path=pathlib.Path('/mnt/data/dodena_zyxel_traffic_diag.json')
        if not path.exists(): self.skipTest('Private report not shipped')
        samples=json.loads(path.read_text())['access_points'][0]['samples']
        for cmd, count in zip(COMMANDS,(16,5)):
            a,b=[s['commands'][cmd] for s in samples]; rows=[parse_table(x['output'],COMMANDS.index(cmd)+1) for x in (a,b)]
            self.assertEqual(len(rows[0]),count);self.assertEqual(set(rows[0]),set(rows[1]))
            self.assertTrue(all(rows[1][m]['tx']>=r['tx'] and rows[1][m]['rx']>=r['rx'] for m,r in rows[0].items()))
        mac=max(rows[0],key=lambda m:rows[1][m]['tx']-rows[0][m]['tx']);dt=b['monotonic']-a['monotonic']; self.assertAlmostEqual((rows[1][mac]['tx']-rows[0][mac]['tx'])*8/dt/1e6,2.585,places=3)
    def test_rates_and_duplicate(self):
        self.assertNotIn('downstream',self.sample(10,100,200)); v=self.sample(20,1000100,200200);self.assertAlmostEqual(v['downstream'],.8);self.assertAlmostEqual(v['upstream'],.16)
        self.assertEqual(self.sample(20,1000100,200200)['download_total'],1000000)
    def test_roam(self):
        self.sample(10,100,200); self.h.clients[MAC]['ap_id']='b';self.assertNotIn('downstream',self.sample(20,100000,200000));self.assertEqual(self.sample(30,110000,220000)['download_total'],10000)
    def test_band_change(self):
        self.sample(10,10,20);self.station['Slot']='2';self.assertNotIn('downstream',self.sample(20,500,500))
    def test_reconnect(self):
        self.sample(10,10,20);self.station['Time']='new';self.assertNotIn('downstream',self.sample(20,500,500));self.assertNotIn('downstream',self.sample(30,900,900,aid=2))
    def test_reset_and_wrap(self):
        self.sample(10,2**32-1,900);self.assertNotIn('downstream',self.sample(20,1,1000));self.assertEqual(self.sample(30,11,1020)['download_total'],10)
    def test_reboot(self):
        self.sample(10,100,100);self.ap.data['eth_uptime']=5;self.assertNotIn('downstream',self.sample(20,200,200))
    def test_gap_and_impossible_rate(self):
        self.sample(10,0,0);self.assertNotIn('downstream',self.sample(200,100,100));self.assertNotIn('downstream',self.sample(201,10**12,200))
    def test_ambiguity_offline(self):
        self.sample(10,0,0);self.sample(20,100,100);self.m.update(self.h,{MAC:[(self.ap,self.station),(self.ap,self.station)]});self.assertNotIn('downstream',self.m.values(MAC));self.assertNotIn('downstream',self.sample(30,200,200));self.h.clients[MAC].update(observed=False,state=False);self.m.update(self.h,{});self.assertEqual(self.m.values(MAC)['downstream'],0);self.assertEqual(self.m.values(MAC)['download_total'],100);self.h.complete=False;self.m.update(self.h,{});self.assertNotIn('downstream',self.m.values(MAC))
    def test_missing_table(self):
        self.sample(10,0,0);self.ap.data['traffic_tables']={};self.m.update(self.h,{MAC:[(self.ap,self.station)]});self.assertNotIn('downstream',self.sample(30,100,100))
    def test_group_migration(self):
        entries=[NS(platform='dodena_zyxel',entity_id='device_tracker.keep',unique_id=MAC,device_id='old'),NS(platform='dodena_zyxel',entity_id='sensor.keep',unique_id='network_aps',device_id='old'),NS(platform='other',entity_id='device_tracker.other',unique_id=MAC,device_id='old')]; calls=[]
        er=core.sys.modules['homeassistant.helpers.entity_registry'];dr=core.module('homeassistant.helpers.device_registry',async_get=lambda h:NS(async_get_or_create=lambda **kw:NS(id='group')))
        with patch.object(er,'async_get',lambda h:NS(async_update_entity=lambda *a,**kw:calls.append((a,kw))),create=True),patch.object(er,'async_entries_for_config_entry',lambda *a:entries,create=True):migrate(NS(),NS(entry_id='central'))
        self.assertEqual(calls,[(('device_tracker.keep',),{'device_id':'group'})])
    def test_collect_partial_failure(self):
        async def run(commands):
            if commands[0]==COMMANDS[0]:raise ValueError('unsupported')
            return {commands[0]:HEADER+ROW}
        self.assertEqual(set(asyncio.run(collect(NS(run=run)))),{2})
    def test_storage_restart(self):
        saved={MAC:[123,456]}; writes=[]
        class Store:
            def __init__(self,*a):pass
            async def async_load(self):return saved
            async def async_save(self,d):writes.append(d)
            def async_delay_save(self,*a):pass
        with patch.dict(core.sys.modules,{'homeassistant.helpers.storage':NS(Store=Store)}):
            asyncio.run(self.m.storage.load(None));self.assertEqual(self.m.values(MAC)['download_total'],123);self.assertNotIn('downstream',self.sample(10,10000,20000));self.sample(20,10010,20020);asyncio.run(self.m.storage.close());self.assertEqual(writes[-1][MAC],[133,476])
    def test_sensor_metadata(self):
        import importlib
        sensor=core.sys.modules['homeassistant.components.sensor'];dispatcher=core.sys.modules['homeassistant.helpers.dispatcher']
        with patch.object(sensor,'SensorDeviceClass',NS(DATA_SIZE='data_size',DATA_RATE='data_rate')),patch.object(dispatcher,'async_dispatcher_connect',lambda *a:None,create=True):
            mod=importlib.import_module('dodena_zyxel.traffic_sensor');self.h.traffic=self.m;self.h.names={};self.sample(10,0,0);self.sample(20,100,200)
            self.addCleanup(setattr,mod,'SensorDeviceClass',mod.SensorDeviceClass)
            mod.SensorDeviceClass=NS(DATA_SIZE='data_size',DATA_RATE='data_rate')
            entities=[mod.TrafficSensor(self.h,MAC,s,'parent') for s in mod.SPECS];self.assertEqual(len({e._attr_unique_id for e in entities}),6);self.assertEqual(entities[0]._attr_state_class,'measurement');self.assertEqual(entities[2]._attr_state_class,'total_increasing');self.assertEqual(entities[2].native_value,100);self.assertEqual(entities[0].device_info['via_device_id'],'parent')
