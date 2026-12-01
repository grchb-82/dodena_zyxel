from homeassistant.components.device_tracker.config_entry import ScannerEntity
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from .const import DOMAIN
from .tracker_group import TRACKER_INFO
from .name_resolver import label
from homeassistant.core import callback

async def async_setup_entry(hass,entry,async_add_entities):
    if not entry.data.get("central"): return
    hub=hass.data[DOMAIN]; added=set()
    active=True
    @callback
    def update():
        if not active: return
        new=[]
        for mac in hub.clients:
            if mac not in added:
                new.append(Client(hub,mac))
        if new:
            async_add_entities(new)
            added.update(client.mac for client in new)
    def schedule_update():
        hass.loop.call_soon_threadsafe(update)
    unsubscribe=async_dispatcher_connect(hass,DOMAIN+'_clients',schedule_update)
    def cleanup():
        nonlocal active
        active=False
        unsubscribe()
    entry.async_on_unload(cleanup)
    update()

class Client(ScannerEntity):
    _attr_should_poll=False
    _attr_entity_category=None
    _attr_entity_registry_enabled_default=True
    _unrecorded_attributes=frozenset({"roaming_history","candidate_access_points"})
    @property
    def device_info(self):
        return TRACKER_INFO
    def __init__(self,hub,mac):
        self._attr_entity_registry_enabled_default=getattr(hub,"settings",{}).get("auto_enable_trackers",True)
        self.hub=hub; self.mac=mac; self._attr_unique_id=getattr(hub,'tracker_ids',{}).get(mac,mac)
    @property
    def name(self):
        # HA caches its default name property; use a dynamic property instead.
        name = label(self.hub, self.mac)
        return name if name != self.mac else 'WLAN ' + self.mac
    @property
    def unique_id(self): return self._attr_unique_id
    @property
    def source_type(self):
        from homeassistant.components.device_tracker.const import SourceType
        return SourceType.ROUTER
    @property
    def mac_address(self): return self.mac
    @property
    def ip_address(self): return self.hub.clients[self.mac]['station'].get('IPv4')
    @property
    def available(self): return self.hub.clients[self.mac]['state'] is not None
    @property
    def is_connected(self): return self.hub.clients[self.mac]['state'] is True
    @property
    def extra_state_attributes(self):
        from .name_diagnostics import details as name_details
        from .client_history import details
        from .wifi_quality import details as quality_details
        from .roaming_history import recent
        c=self.hub.clients[self.mac]; return {**c['station'],'access_point':c['ap'],'candidate_access_points':c['candidates'],'ssid':c['station'].get('SSID'),'last_roam':c.get('last_roam'),'device_name':label(self.hub,self.mac), **name_details(self.hub,self.mac), **details(self.hub,self.mac), **quality_details(self.hub,self.mac),
            'roaming_history':recent(self.hub,self.mac)}
    @callback
    def _refresh(self):
        if self._tracker_active:
            # HA updates original_name when writing the dynamic entity name.
            self.async_write_ha_state()
    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self._tracker_active=True
        def schedule_refresh():
            self.hass.loop.call_soon_threadsafe(self._refresh)
        unsubscribe=async_dispatcher_connect(self.hass,DOMAIN+'_clients',schedule_refresh)
        def cleanup():
            self._tracker_active=False
            unsubscribe()
        self.async_on_remove(cleanup)
