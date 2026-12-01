from homeassistant.core import callback
from .const import DOMAIN
from .client_manager import Hub
from .coordinator import AP

CENTRAL_PLATFORMS = ['sensor', 'device_tracker', 'button']
AP_PLATFORMS = ['sensor', 'binary_sensor']

async def async_setup(hass, config):
    from .frontend_install import async_install_frontend
    await async_install_frontend(hass)
    return True

async def ensure_central(hass, hub):
    async with hub.central_lock:
        if any(e.data.get('central') for e in hass.config_entries.async_entries(DOMAIN)):
            return
        await hass.config_entries.flow.async_init(DOMAIN, context={'source':'import'}, data={'central':True})

async def async_setup_entry(hass,entry):
    hub=hass.data.setdefault(DOMAIN,Hub())
    if entry.data.get('central'):
        from .settings import CENTRAL_FIELDS, values
        hub.settings=values(entry.options,CENTRAL_FIELDS)
        from .migration import migrate_entities, inspect_legacy_network, enable_legacy_trackers
        migrate_entities(hass,entry,hub)
        from .tracker_group import migrate as migrate_tracker_group
        migrate_tracker_group(hass,entry)
        if hub.settings["auto_enable_trackers"]:
            enable_legacy_trackers(hass,entry)
        from .client_history import setup, unload
        await setup(hass,hub)
        from . import roaming_history, traffic_monitor
        try:
            await hub.name_resolver.load(hass)
            await roaming_history.setup(hass,hub)
            await traffic_monitor.setup(hass,hub)
            await hass.config_entries.async_forward_entry_setups(entry,CENTRAL_PLATFORMS)
        except BaseException:
            try:
                await hub.name_resolver.close()
                await roaming_history.unload(hub)
                await traffic_monitor.unload(hub)
            finally:
                await unload(hass,hub)
            raise
        hub.registry_ready=True
        hub.update(hass)
        try:
            inspect_legacy_network(hass,entry)
        except Exception:
            # Optional inspection must not prevent the integration from loading.
            import logging
            logging.getLogger(__name__).exception("Legacy network inspection failed")
        return True
    ap=AP(hass,entry)
    try: await ap.async_config_entry_first_refresh()
    except BaseException:
        await ap.ssh.close(); raise
    hub.aps[entry.entry_id]=ap
    @callback
    def publish():
        hub.update(hass)
    entry.async_on_unload(ap.async_add_listener(publish))
    try:
        await hass.config_entries.async_forward_entry_setups(entry,AP_PLATFORMS)
    except BaseException:
        hub.aps.pop(entry.entry_id,None)
        await ap.ssh.close()
        hub.update(hass)
        raise
    hub.update(hass)
    hass.async_create_task(ensure_central(hass,hub))
    return True

async def async_unload_entry(hass,entry):
    hub=hass.data[DOMAIN]
    if entry.data.get('central'):
        result=await hass.config_entries.async_unload_platforms(entry,CENTRAL_PLATFORMS)
        if result:
            hub.registry_ready=False
            from .client_history import unload
            from . import roaming_history, traffic_monitor
            try:
                await hub.name_resolver.close()
                await roaming_history.unload(hub)
                await traffic_monitor.unload(hub)
            finally:
                await unload(hass,hub)
        return result
    if not await hass.config_entries.async_unload_platforms(entry,AP_PLATFORMS): return False
    ap=hub.aps.pop(entry.entry_id)
    await ap.ssh.close()
    hub.update(hass)
    return True
