from homeassistant.components.sensor import SensorEntity, SensorStateClass
from .const import DOMAIN
from .settings import fresh_limit
from homeassistant.core import callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from .network import DEVICE_INFO, snapshot, dashboard_data
from .name_resolver import label

from .entity import Base
from .sensor_definitions import specs, NETWORK_SPECS
from .formatters import format_value, FORMATTED_UNITS
from .display_sensor import CompactAPSensor, decimal_separator
from homeassistant.const import EntityCategory

class Sensor(Base,SensorEntity):
    def __init__(self,ap,key,name,unit,icon):
        super().__init__(ap,key,name,icon); self._attr_native_unit_of_measurement=unit
        if unit=='Mbit/s': self._attr_suggested_display_precision=2
        if unit in FORMATTED_UNITS: self._attr_entity_category=EntityCategory.DIAGNOSTIC
        if key.endswith(('_bytes','_packets','_bcast','_fcs','_retry','_collisions')): self._attr_state_class=SensorStateClass.TOTAL_INCREASING
        elif unit in ('%','Mbit/s'): self._attr_state_class=SensorStateClass.MEASUREMENT
    @property
    def native_value(self): return self.coordinator.data.get(self.key)

async def async_setup_entry(hass,entry,async_add_entities):
    from .connection_diagnostics import ap_sensors, central_sensors
    hub=hass.data[DOMAIN]
    if entry.data.get('central'):
        from .name_diagnostics import sensors as name_sensors
        from .client_discovery import sensors as discovery_sensors
        async_add_entities([NetworkSensor(hub,*s) for s in NETWORK_SPECS] +
                           [CompactNetworkSensor(hub,*s) for s in NETWORK_SPECS if s[2] in FORMATTED_UNITS] +
                           name_sensors(hub) + discovery_sensors(hub) + central_sensors(hub))
        from .traffic_sensor import setup as setup_traffic_sensors
        await setup_traffic_sensors(hass,entry,async_add_entities)
    else:
        ap=hub.aps[entry.entry_id]
        async_add_entities([Sensor(ap,*s) for s in specs()] + [APClients(hub,ap)] + ap_sensors(ap) +
                           [CompactAPSensor(ap,*s) for s in specs() if s[2] in FORMATTED_UNITS])


class NetworkSensor(SensorEntity):
    _unrecorded_attributes=frozenset({"dodena_zyxel_dashboard","observed_clients","recent_changes","clients"})
    _attr_should_poll=False
    _attr_has_entity_name=True
    _attr_device_info=DEVICE_INFO
    def __init__(self,hub,key,name,unit,icon):
        self.hub=hub; self.key=key; self._attr_unique_id='network_'+key
        self._attr_name=name; self._attr_native_unit_of_measurement=unit; self._attr_icon='mdi:'+icon
        if unit=='Mbit/s':
            self._attr_suggested_display_precision=2
            self._attr_state_class=SensorStateClass.MEASUREMENT
        if unit in FORMATTED_UNITS: self._attr_entity_category=EntityCategory.DIAGNOSTIC
    @property
    def native_value(self): return snapshot(self.hub)[self.key]
    @property
    def extra_state_attributes(self):
        data=snapshot(self.hub)
        if self.key=='clients':
            overview=dashboard_data(self.hub)
            return {'complete':data['complete'],'observed_clients':overview['client_list'], 'dodena_zyxel_dashboard':overview}
        if self.key=='ssids': return {'clients_by_ssid':data['ssid_counts'],'complete':data['complete']}
        if self.key=='roaming_24h':
            from .roaming_history import recent
            return {'recent_changes':recent(self.hub,limit=20),'scope':'observed AP changes, retained history'}
        if self.key=='weak_clients':
            from .wifi_quality import details
            return {'coverage_complete':data['quality_coverage_complete'], 'clients':[{'mac':mac,'name':label(self.hub,mac), **details(self.hub,mac)} for mac,c in self.hub.clients.items() if c.get('observed') and details(self.hub,mac)['persistently_weak']]}
        if self.key=='roaming': return {'scope':'since Home Assistant integration startup'}
        return None
    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        active=True
        @callback
        def refresh():
            if active: self.async_write_ha_state()
        def schedule(): self.hass.loop.call_soon_threadsafe(refresh)
        unsub=async_dispatcher_connect(self.hass,DOMAIN+'_clients',schedule)
        def cleanup():
            nonlocal active
            active=False; unsub()
        self.async_on_remove(cleanup)

class APClients(NetworkSensor):
    def __init__(self,hub,ap):
        self.hub=hub; self.ap=ap
        self._attr_unique_id=f'{ap.entry.unique_id}_associated_clients'
        self._attr_name='Associated WLAN clients'
        self._attr_icon='mdi:account-group'
        self._attr_device_info={'identifiers':{(DOMAIN,ap.entry.unique_id)},'name':ap.entry.title}
    @property
    def available(self):
        import time
        return bool(self.ap.last_update_success and self.ap.data and self.ap.data.get('clients_valid') and time.monotonic()-self.ap.sample<=fresh_limit(self.ap))
    @property
    def native_value(self):
        from .client_devices import ap_clients
        return len(ap_clients(self.hub,self.ap.entry.entry_id)) if self.available else None
    @property
    def extra_state_attributes(self):
        from .client_devices import ap_clients
        return {'clients':ap_clients(self.hub,self.ap.entry.entry_id)} if self.available else {}


class CompactNetworkSensor(NetworkSensor):
    def __init__(self, hub, key, name, unit, icon):
        # Do not initialize a numeric sensor's metadata for a text state.
        super().__init__(hub, key, name + ' (compact)', None, icon)
        self._attr_unique_id += '_compact'
        self.unit = unit

    @property
    def native_value(self):
        return format_value(snapshot(self.hub)[self.key], self.unit, decimal_separator(self.hass))
