import asyncio, unittest, types, importlib
import test_core as core
from unittest.mock import patch

class TrackerTest(unittest.IsolatedAsyncioTestCase):
    async def test_worker_dispatch(self):
        callbacks=[]; cleanup=[]; added=[]
        def connect(hass,signal,fn):
            callbacks.append(fn); return lambda: callbacks.remove(fn)
        core.module('homeassistant.components'); core.module('homeassistant.components.device_tracker'); core.module('homeassistant.components.device_tracker.config_entry',ScannerEntity=object)
        with patch.object(core.sys.modules['homeassistant.helpers.dispatcher'],'async_dispatcher_connect',connect,create=True), patch.object(core.sys.modules['homeassistant.helpers.entity_registry'],'async_get',lambda h:types.SimpleNamespace(async_get_entity_id=lambda *a:None),create=True):
            tracker=importlib.import_module('dodena_zyxel.device_tracker')
            loop=asyncio.get_running_loop(); hub=types.SimpleNamespace(aps={'a':1,'b':2},clients={}); hass=types.SimpleNamespace(loop=loop,data={'dodena_zyxel':hub})
            def add(entities):
                self.assertIs(asyncio.get_running_loop(),loop); added.extend(entities)
            for name in ('a','b','central'):
                await tracker.async_setup_entry(hass,types.SimpleNamespace(entry_id=name,data={"central":name=="central"},async_on_unload=cleanup.append),add)
            hub.clients['aa:bb:cc:dd:ee:ff']={}
            await asyncio.to_thread(lambda:[f() for f in callbacks]); await asyncio.sleep(0)
            self.assertEqual(len(added),1)
            self.assertTrue(added[0]._attr_entity_registry_enabled_default)
            self.assertIsNone(added[0]._attr_entity_category)
            self.assertEqual(added[0].unique_id,'aa:bb:cc:dd:ee:ff')
            await asyncio.to_thread(lambda:[f() for f in callbacks]); await asyncio.sleep(0)
            self.assertEqual(len(added),1)
            hub.aps.pop('a'); await asyncio.to_thread(lambda:[f() for f in callbacks]); await asyncio.sleep(0)
            self.assertEqual(len(added),1)
            cleanup[0]()
            self.assertEqual(callbacks,[])
