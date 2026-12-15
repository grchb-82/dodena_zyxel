"""Migrate shared entities without changing their IDs."""
from .const import DOMAIN
from .network import tracker_mac
from .registry_access import device_entries

def migrate_entities(hass,entry,hub):
    """Keep entity IDs, names and settings while moving shared entities."""
    from homeassistant.helpers import entity_registry as er
    registry=er.async_get(hass)
    for old in hass.config_entries.async_entries(DOMAIN):
        for entity in list(er.async_entries_for_config_entry(registry,old.entry_id)):
            if entity.platform!=DOMAIN: continue
            mac=tracker_mac(entity.unique_id) if entity.entity_id.startswith('device_tracker.') else None
            if mac is None and not (entity.entity_id.startswith('sensor.') and entity.unique_id.startswith('network_')): continue
            if old.entry_id!=entry.entry_id:
                registry.async_update_entity(entity.entity_id,config_entry_id=entry.entry_id,device_id=None)
            if mac is not None:
                hub.tracker_ids.setdefault(mac,entity.unique_id)
                hub.clients.setdefault(mac,{'station':{'MAC':mac},'state':None,'observed':False,'ap':None,'ap_id':None,'candidates':[],'last_roam':None,'missing_since':None,'last':None})


def inspect_legacy_network(hass, entry):
    """Report a leftover 0.1.2 network record; never delete user device metadata."""
    import logging
    from homeassistant.helpers import device_registry as dr, entity_registry as er
    from .network import NETWORK_ID
    logger = logging.getLogger(__name__)
    devices = dr.async_get(hass)
    entities = er.async_get(hass)
    owned = {e.entry_id for e in hass.config_entries.async_entries(DOMAIN)
             if not e.data.get('central')}
    for device in device_entries(devices):
        if (device.config_entry_id in owned
                and device.name == 'DODENA Zyxel – Netzwerk'
                and (DOMAIN, NETWORK_ID) in device.identifiers):
            count = len(er.async_entries_for_device(entities, device.id,
                                                    include_disabled_entities=True))
            logger.info('Legacy network device retained under old AP; %d entity registry entries. '
                        'No automatic deletion to protect device references.', count)


TRACKER_ENABLE_MIGRATION = 'tracker_enable_migration_016'


def enable_legacy_trackers(hass, entry):
    """Once per central entry, enable only integration-disabled WLAN trackers."""
    if not entry.data.get('central') or entry.data.get(TRACKER_ENABLE_MIGRATION):
        return 0
    from homeassistant.helpers import entity_registry as er
    registry = er.async_get(hass)
    count = 0
    for entity in list(er.async_entries_for_config_entry(registry, entry.entry_id)):
        if (entity.platform == DOMAIN
                and entity.entity_id.startswith('device_tracker.')
                and tracker_mac(entity.unique_id) is not None
                and entity.disabled_by == er.RegistryEntryDisabler.INTEGRATION):
            registry.async_update_entity(entity.entity_id, disabled_by=None)
            count += 1
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, TRACKER_ENABLE_MIGRATION: True})
    import logging
    logging.getLogger(__name__).info('Tracker migration 0.1.6: enabled %d WLAN trackers', count)
    return count
