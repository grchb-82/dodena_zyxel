import asyncio, types, unittest
from unittest.mock import patch
import test_core as core
from dodena_zyxel.migration import migrate_entities

class CentralTest(unittest.IsolatedAsyncioTestCase):
    async def test_single_creation(self):
        entries=[]; calls=[]
        async def init(*args,**kwargs):
            calls.append(kwargs); await asyncio.sleep(0)
            entries.append(types.SimpleNamespace(data={'central':True}))
        hass=types.SimpleNamespace(config_entries=types.SimpleNamespace(async_entries=lambda _:entries,flow=types.SimpleNamespace(async_init=init)))
        hub=core.hubmod.Hub()
        await asyncio.gather(*(core.hubmod.ensure_central(hass,hub) for _ in range(3)))
        self.assertEqual(len(calls),1)
    async def test_migration(self):
        central=types.SimpleNamespace(entry_id='central'); ap=types.SimpleNamespace(entry_id='a')
        mac='aa:bb:cc:dd:ee:ff'
        def entity(uid, eid, platform='dodena_zyxel'):
            return types.SimpleNamespace(unique_id=uid,entity_id=eid,platform=platform)
        entities={'a':[entity(mac,'device_tracker.original'),entity('client_11:22:33:44:55:66','device_tracker.legacy'),entity('network_aps','sensor.original'),entity('serial_cpu','sensor.cpu'),entity('client_x','device_tracker.other','other')], 'central':[]}
        calls=[]
        registry=types.SimpleNamespace(async_update_entity=lambda eid,**kw:calls.append((eid,kw)))
        hass=types.SimpleNamespace(config_entries=types.SimpleNamespace(async_entries=lambda _:[ap,central]))
        er=core.sys.modules['homeassistant.helpers.entity_registry']; hub=core.hubmod.Hub()
        with patch.object(er,'async_get',lambda _:registry,create=True),patch.object(er,'async_entries_for_config_entry',lambda r,e:entities[e],create=True):
            migrate_entities(hass,central,hub)
        self.assertEqual([c[0] for c in calls],['device_tracker.original','device_tracker.legacy','sensor.original'])
        self.assertTrue(all(c[1]=={'config_entry_id':'central','device_id':None} for c in calls))
        self.assertIsNone(hub.clients[mac]['state'])
        self.assertEqual(hub.tracker_ids[mac],mac)
        self.assertEqual(hub.tracker_ids['11:22:33:44:55:66'],'client_11:22:33:44:55:66')
