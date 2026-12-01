"""Regression tests for the name-only fix and the central refresh button."""
import asyncio
import json
from pathlib import Path
from types import SimpleNamespace as NS, ModuleType
import unittest
from unittest.mock import AsyncMock, patch
import test_core as core
from dodena_zyxel.name_resolver import NameResolver, clean, registry_names
from dodena_zyxel.name_diagnostics import snapshot

MAC = 'aa:bb:cc:dd:ee:ff'
IP = '192.0.2.2'


def client(ip=IP, observed=True):
    return {'state': True if observed else None, 'observed': observed,
            'station': {'IPv4': ip} if ip else {}}


def make_hub(clients=None):
    r = NameResolver()
    return NS(name_resolver=r, clients=clients if clients is not None else {MAC: client()},
              settings={'dns_server': '192.0.2.1'}, registry_ready=True,
              complete=True, configured_count=1, aps={})


def make_hass():
    return NS(async_create_task=asyncio.create_task,
              async_add_executor_job=AsyncMock(return_value=None))


class Names022(unittest.IsolatedAsyncioTestCase):
    def test_generated_labels(self):
        for value in (MAC, MAC.upper(), 'WLAN '+MAC,
                      'DODENA Zyxel – Zentrale WLAN '+MAC,
                      'DODENA Zyxel - Netzwerk Client '+MAC,
                      'device_tracker.dodena_zyxel_zentrale_wlan_aa_bb_cc_dd_ee_ff',
                      'device_tracker.dodena_zyxel_zentrale_wlan_aa_bb_cc_dd_ee_ff_2',
                      'AA-BB-CC-DD-EE-FF', 'client_aabbccddeeff', 'PC-AA-BB-CC-DD-EE-FF.local'):
            with self.subTest(value=value):
                self.assertIsNone(clean(value))
                self.assertIsNone(clean(value, False))
        self.assertEqual(clean('Kamera '+MAC), 'Kamera '+MAC)
        self.assertEqual(clean('Test-Galaxy-A16'), 'Test-Galaxy-A16')

    def test_owned_and_foreign_names(self):
        # Even an old registry entry without current config_entry_id must not
        # suppress DNS with a stale generated integration name.
        own = NS(config_entry_id=None, config_entries={'ap'}, name='Old DNS name',
                 name_by_user=None, connections=set(),
                 identifiers={('dodena_zyxel','client_'+MAC)})
        foreign = NS(config_entry_id='foreign', name='DODENA Zyxel – Zentrale WLAN '+MAC,
                     name_by_user=None, connections={('mac',MAC)}, identifiers=set())
        entity = NS(entity_id='device_tracker.generated', unique_id=MAC,
                    platform='dodena_zyxel', name=None, original_name='Generated')
        devices = NS(devices={'a':own, 'b':foreign})
        entities = NS(entities={'t':entity})
        h = NS(config_entries=NS(async_entries=lambda _: [NS(entry_id='ap')]))
        core.module('homeassistant.helpers.device_registry', async_get=lambda _:devices)
        er = core.sys.modules['homeassistant.helpers.entity_registry']
        with patch.object(er,'async_get',lambda _:entities,create=True):
            self.assertNotIn(MAC,registry_names(h))
            foreign.name='Router phone'
            self.assertEqual(registry_names(h)[MAC], 'Router phone')
            self.assertEqual(registry_names(h).sources[MAC], 'registry_device')
            own.name_by_user='My phone'
            self.assertEqual(registry_names(h)[MAC], 'My phone')
            self.assertEqual(registry_names(h).sources[MAC], 'manual_device')

    async def test_force_bypasses_cache_and_publishes(self):
        hub=make_hub(); r=hub.name_resolver; h=make_hass()
        with patch('dodena_zyxel.name_resolver.registry_names',return_value={}), \
             patch('dodena_zyxel.name_resolver.reverse_ptr',new=AsyncMock(return_value='HS100')) as ptr, \
             patch.object(r,'publish') as publish:
            r.refresh(h,hub)
            await r.task
            self.assertEqual(hub.names[MAC], 'HS100')
            self.assertEqual(r.details[MAC]['name_source'], 'router_dns')
            self.assertEqual(snapshot(hub)['dns_success'],1)
            self.assertTrue(r.details[MAC]['last_name_lookup'])
            publish.assert_called_once_with(h,hub)
            ptr.return_value='Updated name'
            r.refresh(h,hub)
            self.assertEqual(ptr.await_count,1)
            await r.force_refresh(h,hub)
            self.assertEqual(ptr.await_count,2)
            self.assertEqual(hub.names[MAC], 'Updated name')
            self.assertEqual(snapshot(hub)['dns_failed'],0)

    async def test_force_all_eligible_and_manual_priority(self):
        clients={f'aa:bb:cc:dd:ee:{i:02x}':client(f'192.0.2.{i+2}') for i in range(36)}
        manual=next(iter(clients)); offline='aa:bb:cc:dd:ee:fe'; no_ip='aa:bb:cc:dd:ee:fd'
        clients[offline]=client('192.0.2.200',False)
        clients[no_ip]=client(None)
        hub=make_hub(clients); r=hub.name_resolver; h=make_hass()
        running=peak=0; queried=[]
        async def ptr(ip,server):
            nonlocal running,peak
            queried.append(ip); running+=1; peak=max(peak,running)
            await asyncio.sleep(0)
            running-=1
            return 'Device-'+ip.rsplit('.',1)[1]
        with patch('dodena_zyxel.name_resolver.registry_names',return_value={manual:'Manual'}), \
             patch('dodena_zyxel.name_resolver.reverse_ptr',side_effect=ptr), patch.object(r,'publish'):
            await r.force_refresh(h,hub)
        self.assertEqual(len(queried),35)
        self.assertLessEqual(peak,4)
        self.assertNotIn('192.0.2.2',queried)
        self.assertNotIn('192.0.2.200',queried)
        self.assertEqual(hub.names[manual],'Manual')
        self.assertEqual(snapshot(hub)['dns_success'],35)
        self.assertEqual(snapshot(hub)['dns_no_ip'],1)

    async def test_failure_preserves_name_and_reports_reason(self):
        hub=make_hub(); r=hub.name_resolver; h=make_hass()
        r.saved.put(MAC,IP,'Old name')
        with patch('dodena_zyxel.name_resolver.registry_names',return_value={}), \
             patch('dodena_zyxel.name_resolver.reverse_ptr',new=AsyncMock(return_value='wlan0')), \
             patch.object(r,'publish'):
            await r.force_refresh(h,hub)
        self.assertEqual(hub.names[MAC],'Old name')
        self.assertEqual(r.details[MAC]['name_source'],'cached_dns')
        self.assertEqual(snapshot(hub)['dns_failed'],1)
        self.assertIn('router_no_usable_ptr', r.details[MAC]['dns_error'])
        self.assertIn('system_no_usable_name', r.details[MAC]['dns_error'])
        h.async_add_executor_job.assert_awaited_once()

    async def test_inflight_ip_change_discards_stale_answer(self):
        hub=make_hub(); r=hub.name_resolver; h=make_hass()
        async def ptr(ip,server):
            hub.clients[MAC]=client('192.0.2.3')
            return 'Wrong device'
        with patch('dodena_zyxel.name_resolver.registry_names',return_value={}), \
             patch('dodena_zyxel.name_resolver.reverse_ptr',side_effect=ptr), patch.object(r,'publish'):
            await r.force_refresh(h,hub)
        self.assertEqual(hub.names[MAC],MAC)
        self.assertIsNone(r.saved.get(MAC,IP))
        self.assertEqual(r.saved.last_ip(MAC),'192.0.2.3')
        self.assertEqual(r.details[MAC]['dns_status'],'pending')

    async def test_offline_cache_and_disabled_dns(self):
        hub=make_hub({MAC:client(None,False)}); r=hub.name_resolver; h=make_hass()
        r.saved.put(MAC,IP,'Offline phone')
        with patch('dodena_zyxel.name_resolver.registry_names',return_value={}), \
             patch('dodena_zyxel.name_resolver.reverse_ptr',new=AsyncMock()) as ptr, patch.object(r,'publish'):
            await r.force_refresh(h,hub)
            self.assertEqual(hub.names[MAC],'Offline phone')
            self.assertEqual(r.details[MAC]['last_known_ip'],IP)
            hub.clients[MAC]=client()
            hub.settings['dns_lookup']=False
            await r.force_refresh(h,hub)
            self.assertEqual(hub.names[MAC],MAC)
            self.assertEqual(r.details[MAC]['dns_status'],'disabled')
            ptr.assert_not_awaited()

    async def test_cancel_on_unload_and_double_press(self):
        hub=make_hub(); r=hub.name_resolver; h=make_hass(); started=asyncio.Event()
        async def ptr(ip,server):
            started.set()
            await asyncio.Event().wait()
        with patch('dodena_zyxel.name_resolver.registry_names',return_value={}), \
             patch('dodena_zyxel.name_resolver.reverse_ptr',side_effect=ptr) as p, patch.object(r,'publish'):
            task=asyncio.create_task(r.force_refresh(h,hub))
            await asyncio.wait_for(started.wait(),1)
            await r.force_refresh(h,hub)
            self.assertEqual(p.await_count,1)
            hub.registry_ready=False
            await r.close()
            await asyncio.gather(task, return_exceptions=True)
            self.assertFalse(r.manual_running)
            self.assertIsNone(r.task)
            self.assertEqual(r.results,{})

    async def test_real_diagnostic_names_with_mocked_dns(self):
        path=Path('/mnt/data/dodena_zyxel_name_ssh.json')
        if not path.exists(): self.skipTest('Private diagnostic report not shipped')
        data=json.loads(path.read_text())['clients_by_mac']
        clients={mac:client(rows[0]['station']['IPv4']) for mac,rows in data.items()}
        names={rows[0]['station']['IPv4']:rows[0]['reverse_dns']['name'] for rows in data.values()}
        hub=make_hub(clients); r=hub.name_resolver; h=make_hass()
        h.async_add_executor_job.side_effect=lambda fn,ip:names[ip]
        with patch('dodena_zyxel.name_resolver.registry_names',return_value={}), \
             patch('dodena_zyxel.name_resolver.reverse_ptr',new=AsyncMock(return_value=None)), patch.object(r,'publish'):
            await r.force_refresh(h,hub)
        self.assertEqual(snapshot(hub)['dns_success'],3)
        self.assertEqual(snapshot(hub)['dns_failed'],2)
        for mac, rows in data.items():
            expected=clean(rows[0]['reverse_dns']['name']) or mac
            self.assertEqual(hub.names[mac],expected)

    async def test_diagnostics_export_no_identifiers(self):
        from dodena_zyxel.diagnostics import async_get_config_entry_diagnostics
        hub=make_hub(); r=hub.name_resolver
        r.details[MAC]={'dns_status':'success','last_known_ip':IP,'name_source':'system_dns'}
        h=NS(data={'dodena_zyxel':hub}); entry=NS(data={'central':True},options=hub.settings)
        result=await async_get_config_entry_diagnostics(h,entry)
        serialized=json.dumps(result)
        self.assertNotIn(IP,serialized); self.assertNotIn(MAC,serialized)
        self.assertNotIn('192.0.2.1',serialized)
        self.assertEqual(result['name_resolution']['dns_success'],1)

    async def test_button_central_only_and_dispatch(self):
        import importlib
        core.module('homeassistant.components.button', ButtonEntity=object)
        module=importlib.import_module('dodena_zyxel.button')
        r=NS(force_refresh=AsyncMock()); hub=NS(name_resolver=r); h=NS(data={'dodena_zyxel':hub}); added=[]
        await module.async_setup_entry(h,NS(data={}),added.extend)
        self.assertEqual(added,[])
        await module.async_setup_entry(h,NS(data={'central':True}),added.extend)
        self.assertEqual(len(added),1); self.assertEqual(added[0]._attr_unique_id,'network_refresh_names')
        added[0].hass=h; await added[0].async_press()
        r.force_refresh.assert_awaited_once_with(h,hub)

    def test_dynamic_tracker_name(self):
        import importlib.util
        # Isolated module load: do not pollute the later thread-dispatch test.
        stub=ModuleType('homeassistant.components.device_tracker.config_entry')
        stub.ScannerEntity=object
        dispatcher=core.sys.modules['homeassistant.helpers.dispatcher']
        spec=importlib.util.spec_from_file_location('dodena_zyxel._test_tracker',core.ROOT/'custom_components/dodena_zyxel/device_tracker.py')
        module=importlib.util.module_from_spec(spec)
        with patch.dict(core.sys.modules,{stub.__name__:stub}), patch.object(dispatcher,'async_dispatcher_connect',lambda *a:None,create=True):
            spec.loader.exec_module(module)
        hub=NS(names={},tracker_ids={MAC:'client_'+MAC})
        entity=module.Client(hub,MAC)
        self.assertEqual(entity.name,'WLAN '+MAC)
        hub.names[MAC]='HS100'
        self.assertEqual(entity.name,'HS100')
        self.assertEqual(entity.unique_id,'client_'+MAC)

    async def test_registry_failure_still_allows_dns(self):
        hub=make_hub(); r=hub.name_resolver; h=make_hass()
        with patch('dodena_zyxel.name_resolver.registry_names',side_effect=RuntimeError('registry unavailable')), \
             patch('dodena_zyxel.name_resolver.reverse_ptr',new=AsyncMock(return_value='Phone')), patch.object(r,'publish'):
            with self.assertLogs('dodena_zyxel.name_resolver',level='WARNING'):
                await r.force_refresh(h,hub)
            self.assertEqual(hub.names[MAC],'Phone')
            self.assertEqual(snapshot(hub)['dns_success'],1)
            self.assertFalse(snapshot(hub)['registry_available'])

    async def test_storage_failure_does_not_interrupt_names(self):
        hub=make_hub(); r=hub.name_resolver; h=make_hass()
        from unittest.mock import Mock
        r.saved.store=NS(async_delay_save=Mock(side_effect=OSError('unavailable')))
        with patch('dodena_zyxel.name_resolver.registry_names',return_value={}), \
             patch('dodena_zyxel.name_resolver.reverse_ptr',new=AsyncMock(return_value='Phone')), patch.object(r,'publish'):
            with self.assertLogs('dodena_zyxel.name_cache',level='WARNING'):
                await r.force_refresh(h,hub)
        self.assertEqual(hub.names[MAC],'Phone')
        self.assertEqual(r.saved.get(MAC,IP),'Phone')
        self.assertIsNone(r.saved.store)

    async def test_refresh_cancels_automatic_query(self):
        hub=make_hub(); r=hub.name_resolver; h=make_hass(); started=asyncio.Event(); calls=0
        async def ptr(ip,server):
            nonlocal calls
            calls += 1
            if calls == 1:
                started.set()
                await asyncio.Event().wait()
            return 'New name'
        with patch('dodena_zyxel.name_resolver.registry_names',return_value={}), \
             patch('dodena_zyxel.name_resolver.reverse_ptr',side_effect=ptr), patch.object(r,'publish'):
            r.refresh(h,hub)
            await asyncio.wait_for(started.wait(),1)
            original=r.task
            await r.force_refresh(h,hub)
            self.assertTrue(original.cancelled())
            self.assertEqual(calls,2)
            self.assertEqual(hub.names[MAC],'New name')

    async def test_name_publication_reuses_ap_registry_without_move(self):
        from unittest.mock import Mock
        hub=make_hub(); r=hub.name_resolver; h=make_hass()
        hub.clients[MAC].update(ap_id='ap',ap='AP')
        hub.aps={'ap':NS(entry=NS(unique_id='serial'))}
        h.config_entries=NS(async_entries=lambda _:[NS(entry_id='ap',data={})])
        device=NS(id='original', config_entry_id='ap', identifiers={('dodena_zyxel','client_'+MAC)},
                  connections=set(), via_device_id='parent', name=MAC, name_by_user=None)
        def update_device(id, **kwargs):
            self.assertEqual(id,'original')
            self.assertEqual(set(kwargs),{'name'})
            device.name=kwargs['name']
        registry=NS(devices={'original':device},async_get_device_by_identifier=lambda *a:NS(id='parent'),
                    async_update_device=Mock(side_effect=update_device),async_get_or_create=Mock())
        dr=ModuleType('homeassistant.helpers.device_registry'); dr.async_get=lambda _:registry
        er=core.sys.modules['homeassistant.helpers.entity_registry']
        dispatcher=core.sys.modules['homeassistant.helpers.dispatcher']
        with patch.dict(core.sys.modules,{dr.__name__:dr}), \
             patch.object(er,'async_get',lambda _:None,create=True), \
             patch.object(er,'async_entries_for_device',lambda *a,**k:[],create=True), \
             patch.object(dispatcher,'async_dispatcher_send') as send, \
             patch('dodena_zyxel.name_resolver.registry_names',return_value={}), \
             patch('dodena_zyxel.name_resolver.reverse_ptr',new=AsyncMock(return_value='Phone')):
            await r.force_refresh(h,hub)
            self.assertEqual(device.name,'Phone')
            registry.async_update_device.assert_called_once_with('original',name='Phone')
            registry.async_get_or_create.assert_not_called()
            self.assertEqual(send.call_count,2)
            device.name_by_user='Manual'
            await r.force_refresh(h,hub)
            self.assertEqual(registry.async_update_device.call_count,1)
