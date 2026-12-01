import asyncio
import types
import unittest
from unittest.mock import patch, AsyncMock
import test_core
from dodena_zyxel.name_resolver import NameResolver, clean
from dodena_zyxel.dns_resolver import local_ip, reverse_ptr
from dodena_zyxel.name_cache import NameCache
from dodena_zyxel.settings import values,CENTRAL_FIELDS,AP_FIELDS
NS=types.SimpleNamespace
MAC='aa:bb:cc:dd:ee:ff'
IP='192.0.2.2'
class DNS(unittest.IsolatedAsyncioTestCase):
    def test_settings_and_filter(self):
        self.assertEqual(values({},CENTRAL_FIELDS)['dns_cache_seconds'],86400)
        self.assertEqual(values({'dns_server':'8.8.8.8'},CENTRAL_FIELDS)['dns_server'],'')
        self.assertEqual(values({'dns_server':'192.0.2.1'},CENTRAL_FIELDS)['dns_server'],'192.0.2.1')
        self.assertNotIn('dns_server',values({},AP_FIELDS))
        for n in ['wlan0','eth0.local','lwip0','localhost','unknown']:
            self.assertIsNone(clean(n))
        self.assertEqual(clean('wlan0',False),'wlan0')
        self.assertEqual(clean('HS100'),'HS100')
        self.assertIsNone(local_ip('127.0.0.1'))
    async def test_preferred_ptr(self):
        r=NameResolver(); execjob=AsyncMock(return_value='system')
        h=NS(async_add_executor_job=execjob)
        with patch('dodena_zyxel.name_resolver.reverse_ptr',new=AsyncMock(return_value='Router-phone')) as ptr:
            await r.resolve(h,[(MAC,IP)],('192.0.2.1',86400,300,True))
            ptr.assert_awaited_once_with(IP,'192.0.2.1')
        execjob.assert_not_awaited()
        self.assertEqual(r.saved.get(MAC,IP),'Router-phone')
        self.assertIsNone(r.saved.get(MAC,'192.0.2.3'))
    async def test_generic_falls_back_and_failure_preserves(self):
        r=NameResolver(); h=NS(async_add_executor_job=AsyncMock(return_value='HS100'))
        config=('192.0.2.1',86400,300,True)
        with patch('dodena_zyxel.name_resolver.reverse_ptr',new=AsyncMock(return_value='wlan0')):
            await r.resolve(h,[(MAC,IP)],config)
        self.assertEqual(r.saved.get(MAC,IP),'HS100')
        h.async_add_executor_job.return_value=None
        with patch('dodena_zyxel.name_resolver.reverse_ptr',new=AsyncMock(return_value=None)):
            await r.resolve(h,[(MAC,IP)],config)
        self.assertEqual(r.saved.get(MAC,IP),'HS100')
        self.assertIsNone(r.cache[(MAC,IP)][1])
    async def test_dns_wire_query_mock(self):
        fake=NS(resolve=AsyncMock(return_value=[NS(target='phone.local.')]))
        with patch('dns.asyncresolver.Resolver',return_value=fake):
            self.assertEqual(await reverse_ptr(IP,'192.0.2.1'),'phone.local')
        self.assertEqual(fake.nameservers,['192.0.2.1'])
        self.assertEqual(str(fake.resolve.call_args.args[0]),'2.2.0.192.in-addr.arpa.')
    async def test_cache_load(self):
        store=NS(async_load=AsyncMock(return_value={MAC:{'ip':IP,'name':'Phone'},'invalid':{'ip':IP,'name':'wrong'}}),async_save=AsyncMock(),async_delay_save=lambda *a:None)
        import sys
        module=types.ModuleType('homeassistant.helpers.storage'); module.Store=lambda *a:store
        c=NameCache()
        from dodena_zyxel.name_resolver import mac_key
        with patch.dict(sys.modules,{'homeassistant.helpers.storage':module}):
            await c.load(None,clean,mac_key)
        self.assertEqual(c.get(MAC,IP),'Phone'); self.assertEqual(len(c.records),1)
        await c.close(); store.async_save.assert_awaited_once()
    async def test_cached_name_does_not_override_manual_or_disabled(self):
        r=NameResolver(); r.saved.put(MAC,IP,'Old')
        hub=NS(clients={MAC:{'observed':False,'station':{'IPv4':IP}}},settings={})
        with patch('dodena_zyxel.name_resolver.registry_names',return_value={MAC:'Manual'}):
            r.refresh(NS(),hub); self.assertEqual(hub.names[MAC],'Manual')
        with patch('dodena_zyxel.name_resolver.registry_names',return_value={}):
            r.refresh(NS(),hub); self.assertEqual(hub.names[MAC],'Old')
            hub.settings={'dns_lookup':False}; r.refresh(NS(),hub); self.assertEqual(hub.names[MAC],MAC)
