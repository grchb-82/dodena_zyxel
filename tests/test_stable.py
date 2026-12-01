import unittest, asyncio, json
from types import SimpleNamespace as NS
import test_core
from dodena_zyxel.settings import values,AP_FIELDS,CENTRAL_FIELDS,fresh_limit
from dodena_zyxel.connection_monitor import ConnectionMonitor
from dodena_zyxel.diagnostics import async_get_config_entry_diagnostics
from dodena_zyxel.wifi_quality import QualityMonitor
from dodena_zyxel.roaming_history import RoamingHistory
from datetime import datetime,timezone,timedelta

class StableTests(unittest.TestCase):
    def test_defaults_and_invalid(self):
        self.assertEqual(values({},AP_FIELDS),{'poll_seconds':30,'system_seconds':60,'ntp_seconds':3600})
        self.assertEqual(values({'poll_seconds':0,'system_seconds':True,'ntp_seconds':600},AP_FIELDS),{'poll_seconds':30,'system_seconds':60,'ntp_seconds':600})
        self.assertEqual(values({},CENTRAL_FIELDS)['away_seconds'],120)
        self.assertEqual(fresh_limit(NS(poll_seconds=120)),360)
    def test_backoff_recovery(self):
        m=ConnectionMonitor(30)
        self.assertEqual([m.failure() for _ in range(5)],[60,120,240,300,300])
        self.assertEqual(m.success(1.25),30)
        self.assertEqual(m.snapshot()['recoveries'],1)
        self.assertEqual(m.snapshot()['duration'],1.25)
        self.assertEqual(m.failure(),60)
    def test_custom_quality(self):
        q=QualityMonitor(); h=NS(complete=True,settings={'weak_dbm':-65,'weak_seconds':60})
        a=NS(entry=NS(entry_id='a'),sample=0,poll_seconds=30)
        for t in (0,30,60):
            a.sample=t;q.observe(h,{'mac':[(a,{'RSSI dBm':-70})]})
        self.assertTrue(q.records['mac']['persistently_weak'])
    def test_retention(self):
        r=RoamingHistory(days=2,limit=100);now=datetime.now(timezone.utc)
        r.events=[{'time':(now-timedelta(days=3)).isoformat()}]+[{'time':now.isoformat()}]*101
        self.assertTrue(r.prune(now));self.assertEqual(len(r.events),100)
    def test_diagnostics_allowlist(self):
        entry=NS(data={'host':'secret-host','password':'secret-password','username':'secret-user','host_key':'secret-key'},options={'arbitrary':'secret-option'},entry_id='a')
        ap=NS(last_update_success=True,monitor=ConnectionMonitor(30),raw={'secret-raw':1})
        result=asyncio.run(async_get_config_entry_diagnostics(NS(data={'dodena_zyxel':NS(aps={'a':ap})}),entry))
        self.assertNotIn('secret',json.dumps(result));self.assertTrue(result['online'])
    def test_custom_away(self):
        from unittest.mock import patch
        from dodena_zyxel.client_manager import Hub
        hub=Hub();hub.settings={'away_seconds':60}
        a=NS(entry=NS(entry_id='a',title='a',disabled_by=None),sample=100,last_update_success=True,data={'clients_valid':True,'clients':[{'MAC':'aa:bb:cc:dd:ee:ff','RSSI dBm':'-60'}]})
        hub.aps={'a':a};hass=NS(config_entries=NS(async_entries=lambda _:[a.entry]))
        for t in (100,130,160,190):
            a.sample=t
            if t>100:a.data['clients']=[]
            with patch('dodena_zyxel.client_manager.time.monotonic',return_value=t):hub.update(hass)
        self.assertFalse(hub.clients['aa:bb:cc:dd:ee:ff']['state'])

class AsyncStableTests(unittest.IsolatedAsyncioTestCase):
    async def test_close_interrupts_pending_ssh_and_prevents_reopen(self):
        from dodena_zyxel.ssh import SSH
        session=SSH({}); ready=asyncio.Event(); closed=asyncio.Event()
        class Conn:
            def is_closed(self):return closed.is_set()
            def close(self):closed.set()
            async def wait_closed(self):await closed.wait()
        async def read(n):
            ready.set();await closed.wait();return ''
        async def drain():pass
        session.conn=Conn();session.proc=NS(stdin=NS(write=lambda _:None,drain=drain),stdout=NS(read=read))
        task=asyncio.create_task(session.run(['show cpu status']))
        await asyncio.wait_for(ready.wait(),1)
        await asyncio.wait_for(session.close(),1)
        with self.assertRaises(EOFError):await task
        self.assertIsNone(session.conn)
        with self.assertRaises(RuntimeError):await session.run(['show cpu status'])
    async def test_coordinator_poll_and_failure(self):
        from unittest.mock import patch
        from dodena_zyxel.coordinator import AP
        from dodena_zyxel.const import FAST,SLOW,NTP
        ap=object.__new__(AP);ap.settings=values({'poll_seconds':15,'system_seconds':120,'ntp_seconds':600},AP_FIELDS)
        ap.monitor=ConnectionMonitor(15);ap.entry=NS(unique_id='s');ap.raw={};ap.sample=ap.slow=ap.ntp=0;ap.data=None;ap.last_update_success=True
        calls=[];fail=False
        async def run(commands):
            calls.append(tuple(commands))
            if fail: raise OSError('offline')
            return {k:'test' for k in commands}
        ap.ssh=NS(run=run)
        with patch('dodena_zyxel.coordinator.parse',return_value={'serial':'s','clients':[]}),patch('dodena_zyxel.coordinator.valid_clients',return_value=True),patch('dodena_zyxel.coordinator.time.monotonic',return_value=100):
            ap.data=await ap._async_update_data()
        self.assertEqual(calls[-1],FAST+SLOW+(NTP,))
        with patch('dodena_zyxel.coordinator.parse',return_value={'serial':'s','clients':[]}),patch('dodena_zyxel.coordinator.valid_clients',return_value=True),patch('dodena_zyxel.coordinator.time.monotonic',return_value=115):
            ap.data=await ap._async_update_data()
            self.assertEqual(calls[-1],FAST)
            fail=True
            with self.assertRaises(RuntimeError):await ap._async_update_data()
            self.assertEqual(ap.update_interval.total_seconds(),30)
            fail=False;ap.last_update_success=False
            await ap._async_update_data();self.assertEqual(ap.update_interval.total_seconds(),15)
    async def test_events_disabled_but_inventory_preserved(self):
        from dodena_zyxel.client_history import ClientHistory,publish
        history=ClientHistory();history.baseline=True
        mac='aa:bb:cc:dd:ee:ff';events=[]
        hub=NS(history=history,complete=True,settings={'new_client_events':False},clients={mac:{'station':{},'ap':'AP'}})
        publish(NS(bus=NS(async_fire=lambda *a:events.append(a))),hub,{mac:[(NS(sample=100),{})]},100)
        self.assertFalse(events);self.assertIs(history.records[mac]['known'],False)

class FlowTests(unittest.IsolatedAsyncioTestCase):
    async def test_reconfigure_same_identity_only(self):
        # Stub only flow plumbing, not our validation logic.
        import importlib,sys
        from unittest.mock import patch
        class ConfigFlow:
            def __init_subclass__(cls,**kwargs):super().__init_subclass__()
            def async_show_form(self,**kwargs):return kwargs
            def async_update_reload_and_abort(self,entry,**kwargs):return {'entry':entry,**kwargs}
        class Denied(Exception):pass
        class AbortFlow(Exception):pass
        def make(name,**kwargs):
            import types
            module=types.ModuleType(name);module.__dict__.update(kwargs);return module
        config=make('homeassistant.config_entries',ConfigFlow=ConfigFlow)
        vol=make('voluptuous',Required=lambda k,**kw:k,Schema=lambda x:x,All=lambda *a:a,Coerce=lambda x:x,Range=lambda **kw:kw)
        selector=make('homeassistant.helpers.selector',TextSelector=lambda x:x,TextSelectorConfig=lambda **x:x,TextSelectorType=NS(PASSWORD='password'))
        abort=make('homeassistant.data_entry_flow',AbortFlow=AbortFlow)
        entry=NS(data={'host':'old','port':22,'username':'admin','password':'old-password','host_key':'PINNED','name':'AP'},unique_id='serial')
        supplied={'host':'new','port':22,'username':'admin','password':'new-password','host_key':'UNTRUSTED'}
        with patch.dict(sys.modules,{'homeassistant.config_entries':config,'voluptuous':vol,'homeassistant.helpers.selector':selector,'homeassistant.data_entry_flow':abort}),patch.object(sys.modules['homeassistant'],'config_entries',config,create=True),patch.object(sys.modules['asyncssh'],'PermissionDenied',Denied,create=True):
            flowmod=importlib.import_module('dodena_zyxel.config_flow');flow=flowmod.Flow();flow._get_reconfigure_entry=lambda:entry
            calls=[];serial='serial'
            class SSH:
                def __init__(self,data):calls.append(data)
                async def run(self,commands):return {'serial':serial}
                async def close(self):pass
            with patch.object(flowmod,'SSH',SSH),patch.object(flowmod,'parse',lambda x:x):
                out=await flow.async_step_reconfigure(supplied)
                self.assertIs(out['entry'],entry);self.assertEqual(out['data_updates']['host'],'new');self.assertEqual(calls[-1]['host_key'],'PINNED')
                serial='different';out=await flow.async_step_reconfigure(supplied);self.assertEqual(out['errors']['base'],'wrong_device')
            sys.modules.pop('dodena_zyxel.config_flow',None)

class StorageGuardTests(unittest.IsolatedAsyncioTestCase):
    async def test_malformed_loaded_history_not_overwritten(self):
        from dodena_zyxel.client_history import ClientHistory
        from dodena_zyxel.roaming_history import RoamingHistory
        writes=[]
        class Store:
            def __init__(self,*args):pass
            async def async_load(self):return {'records': [], 'events': [{'time':'bad'}]}
            def async_delay_save(self,*args):writes.append(args)
            async def async_save(self,data):writes.append(data)
        test_core.module('homeassistant.helpers.storage',Store=Store)
        with self.assertRaisesRegex(ValueError,'restore a backup'):
            await ClientHistory().load(None,[])
        with self.assertRaisesRegex(ValueError,'restore a backup'):
            await RoamingHistory().load(None)
        self.assertFalse(writes)
    async def test_dns_disabled(self):
        from unittest.mock import patch
        from dodena_zyxel.name_resolver import NameResolver
        mac='aa:bb:cc:dd:ee:ff'; resolver=NameResolver()
        hub=NS(clients={mac:{'station':{'IPv4':'192.168.1.2'},'observed':True}},settings={'dns_lookup':False})
        with patch('dodena_zyxel.name_resolver.registry_names',return_value={mac:'Manual name'}):
            resolver.refresh(NS(),hub)
        self.assertEqual(hub.names[mac],'Manual name');self.assertIsNone(resolver.task)
