"""Move only existing DODENA trackers to a separate logical device."""
from .const import DOMAIN
from .network import NETWORK_ID, tracker_mac
TRACKER_INFO = {'identifiers': {(DOMAIN, 'wlan_trackers')}, 'name': 'DODENA Zyxel – WLAN-Tracker',
                'manufacturer': 'DODENA', 'model': 'WLAN Trackers'}

def migrate(hass, entry):
    from homeassistant.helpers import device_registry as dr, entity_registry as er
    devices, entities = dr.async_get(hass), er.async_get(hass)
    group = devices.async_get_or_create(config_entry_id=entry.entry_id, **TRACKER_INFO)
    for e in er.async_entries_for_config_entry(entities, entry.entry_id):
        if e.platform == DOMAIN and e.entity_id.startswith('device_tracker.') and tracker_mac(e.unique_id) and e.device_id != group.id:
            entities.async_update_entity(e.entity_id, device_id=group.id)
