import types, unittest
from unittest.mock import patch
import test_core as core
from dodena_zyxel.migration import enable_legacy_trackers, TRACKER_ENABLE_MIGRATION

class TrackerEnableTest(unittest.TestCase):
    def test_scoped_once(self):
        entry=types.SimpleNamespace(entry_id='central',data={'central':True,'other':42})
        def e(i,reason,platform='dodena_zyxel',domain='device_tracker',uid=None):
            return types.SimpleNamespace(entity_id=f'{domain}.e{i}',unique_id=uid or f'aa:bb:cc:dd:ee:{i:02x}',platform=platform,disabled_by=reason)
        rows=[e(1,'integration'),e(2,'user'),e(3,None),e(4,'device'),e(5,'config_entry'),e(6,'integration','other'),e(7,'integration',domain='sensor'),e(8,'integration',uid='invalid'),e(9,'integration',uid='client_aa:bb:cc:dd:ee:09')]
        calls=[]
        def update(eid,**kw):
            calls.append(eid); next(r for r in rows if r.entity_id==eid).disabled_by=kw['disabled_by']
        registry=types.SimpleNamespace(async_update_entity=update)
        hass=types.SimpleNamespace(config_entries=types.SimpleNamespace(async_update_entry=lambda ent,**kw:setattr(ent,'data',kw['data'])))
        er=core.sys.modules['homeassistant.helpers.entity_registry']
        with patch.object(er,'async_get',lambda _:registry,create=True),patch.object(er,'async_entries_for_config_entry',lambda r,e:rows,create=True),patch.object(er,'RegistryEntryDisabler',types.SimpleNamespace(INTEGRATION='integration'),create=True):
            self.assertEqual(enable_legacy_trackers(hass,entry),2)
            self.assertEqual(calls,['device_tracker.e1','device_tracker.e9'])
            self.assertTrue(entry.data[TRACKER_ENABLE_MIGRATION]); self.assertEqual(entry.data['other'],42)
            rows[0].disabled_by='integration'
            self.assertEqual(enable_legacy_trackers(hass,entry),0)
            self.assertEqual(rows[0].disabled_by,'integration')
            self.assertEqual(enable_legacy_trackers(hass,types.SimpleNamespace(data={})),0)
