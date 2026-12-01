"""Stable central detail devices with native HA history and statistics."""
from homeassistant.components.sensor import SensorEntity, SensorStateClass, SensorDeviceClass
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from .const import DOMAIN
from .network import NETWORK_ID
from .name_resolver import label
from .traffic_monitor import details

SPECS = (
 ('downstream','Downstream','Mbit/s','download',False),
 ('upstream','Upstream','Mbit/s','upload',False),
 ('download_total','Download gesamt','B','download-network',True),
 ('upload_total','Upload gesamt','B','upload-network',True),
 ('tx_rate','WLAN TX-Verbindungsrate','Mbit/s','wifi-arrow-down',False),
 ('rx_rate','WLAN RX-Verbindungsrate','Mbit/s','wifi-arrow-up',False),
)

def identifier(mac): return (DOMAIN, 'traffic_'+mac)

class TrafficSensor(SensorEntity):
    _attr_should_poll = False
    _attr_has_entity_name = True
    def __init__(self, hub, mac, spec, parent_id=None):
        self.hub, self.mac = hub, mac
        self.parent_id = parent_id
        self.key, self._attr_name, self._attr_native_unit_of_measurement, icon, total = spec
        self._attr_unique_id = f'traffic_{mac}_{self.key}'
        self._attr_icon = 'mdi:'+icon
        self._attr_state_class = SensorStateClass.TOTAL_INCREASING if total else SensorStateClass.MEASUREMENT
        self._attr_device_class = SensorDeviceClass.DATA_SIZE if total else SensorDeviceClass.DATA_RATE
        self._attr_suggested_display_precision = 0 if self.key in ('tx_rate', 'rx_rate') else 6
        self._attr_suggested_unit_of_measurement = 'GB' if total else 'Mbit/s'

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self._traffic_active=True
        self.async_on_remove(lambda: setattr(self,"_traffic_active",False))

    @property
    def device_info(self):
        return {'identifiers': {identifier(self.mac)}, 'name': label(self.hub,self.mac)+' – WLAN-Details',
                'manufacturer':'DODENA', 'model':'WLAN Client – Traffic', **({'via_device_id': self.parent_id} if self.parent_id else {})}

    @property
    def native_value(self): return details(self.hub,self.mac).get(self.key)

    @property
    def available(self): return self.native_value is not None

    @property
    def extra_state_attributes(self):
        c=self.hub.clients.get(self.mac,{})
        s=c.get('station',{})
        from .formatters import format_value
        from .client_detail_values import decimal_separator
        return {'mac':self.mac,'access_point':c.get('ap'),'ip':s.get('IPv4'), 'ssid':s.get('SSID'), 'band':s.get('Band'), 'signal_dbm':s.get('RSSI dBm'),
                'compact_value':format_value(self.native_value,self._attr_native_unit_of_measurement,decimal_separator(getattr(self, "hass", None)))}

async def setup(hass, entry, add):
    from .client_detail_sensor import ClientDetailSensor, CompactTrafficSensor, SPECS as DETAIL_SPECS
    hub=hass.data[DOMAIN]; added=set(); active=True; entities=[]
    if not getattr(hub,'traffic',None): return
    def update():
        if not active: return
        monitor=hub.traffic
        if not monitor: return
        from homeassistant.helpers import device_registry as dr
        registry=dr.async_get(hass)
        parent=registry.async_get_device_by_identifier((DOMAIN,NETWORK_ID),entry.entry_id)
        for mac in sorted(monitor.storage.totals):
            if mac not in added:
                new=[TrafficSensor(hub,mac,s,parent.id if parent else None) for s in SPECS]
                new.extend(ClientDetailSensor(hub,mac,s,parent.id if parent else None) for s in DETAIL_SPECS)
                new.extend(CompactTrafficSensor(hub,mac,s,parent.id if parent else None) for s in SPECS if s[0] in ("downstream", "upstream", "download_total", "upload_total"))
                added.add(mac); entities.extend(new); add(new)
            device=registry.async_get_device_by_identifier(identifier(mac),entry.entry_id)
            name=label(hub,mac)+' – WLAN-Details'
            if device:
                monitor.device_ids[mac]=device.id
                changes={}
                if not device.name_by_user and device.name!=name:
                    changes['name']=name
                if parent and getattr(device,'via_device_id',None)!=parent.id:
                    changes['via_device_id']=parent.id
                if changes:
                    try: registry.async_update_device(device.id,**changes)
                    except Exception:
                        # Registry naming must not prevent sensor updates.
                        import logging
                        logging.getLogger(__name__).exception('Traffic device name update failed')
        for entity in entities:
            if getattr(entity,'hass',None) and getattr(entity,'entity_id',None) and getattr(entity,'_traffic_active',False):
                entity.async_write_ha_state()
    def schedule(): hass.loop.call_soon_threadsafe(update)
    unsub=async_dispatcher_connect(hass,DOMAIN+'_clients',schedule)
    def cleanup():
        nonlocal active
        active=False; unsub()
    entry.async_on_unload(cleanup)
    update()
