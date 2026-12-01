import types, unittest
from unittest.mock import patch
import test_core as core
from dodena_zyxel.client_devices import reconcile, ap_clients

class ClientDeviceTest(unittest.TestCase):
    def test_move_create_and_protect(self):
        ns=types.SimpleNamespace
        mac='aa:bb:cc:dd:ee:ff'; other='11:22:33:44:55:66'; fresh='22:33:44:55:66:77'
        def dev(id,owner,mac): return ns(id=id,config_entry_id=owner,identifiers=set(),connections={('mac',mac)},via_device_id=None)
        old=dev('old','a',mac); protected=dev('protected','a',other); foreign=dev('foreign','external',fresh)
        devices={d.id:d for d in (old,protected,foreign)}
        moves=[]; creates=[]
        def move(id,**kw):
            moves.append((id,kw)); devices[id].config_entry_id=kw['new_config_entry_id']; devices[id].via_device_id=kw['via_device_id']
        def create(**kw):
            creates.append(kw); d=ns(id='new',config_entry_id=kw['config_entry_id'],identifiers=kw['identifiers'],connections=set(),via_device_id=kw['via_device_id']); devices[d.id]=d
        registry=ns(devices=devices,async_get_device_by_identifier=lambda key,owner:ns(id='parent-'+owner),async_update_device=move,async_get_or_create=create)
        dr=core.module('homeassistant.helpers.device_registry',async_get=lambda _:registry)
        er=core.sys.modules['homeassistant.helpers.entity_registry']
        hub=core.hubmod.Hub(); hub.aps={k:ns(entry=ns(unique_id=k)) for k in ('a','b')}
        def client(mac,target):return {'observed':True,'state':True,'ap_id':target,'ap':target,'station':{'MAC':mac,'SSID':'test'}}
        hub.clients={m:client(m,'b') for m in (mac,other,fresh)}
        hass=ns(config_entries=ns(async_entries=lambda _: [ns(entry_id=k,data={}) for k in ('a','b')]+[ns(entry_id='central',data={'central':True})]))
        with patch.object(er,'async_get',lambda _:None,create=True),patch.object(er,'async_entries_for_device',lambda r,id,**kw:[1] if id=='protected' else [],create=True):
            reconcile(hass,hub); reconcile(hass,hub)
            self.assertEqual(len(moves),1); self.assertEqual(moves[0][0],'old'); self.assertEqual(len(creates),1)
            self.assertEqual(foreign.config_entry_id,'external'); self.assertEqual(protected.config_entry_id,'a')
            self.assertEqual(len(ap_clients(hub,'b')),3)
            hub.clients[mac].update(observed=False,state=None); reconcile(hass,hub); self.assertEqual(len(moves),1)
            self.assertEqual(len(ap_clients(hub,'b')),2)
            hub.clients[mac]=client(mac,'a'); reconcile(hass,hub); self.assertEqual(len(moves),2); self.assertEqual(old.config_entry_id,'a')
