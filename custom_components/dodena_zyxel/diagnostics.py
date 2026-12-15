"""Allowlist only: no raw CLI, credentials, MACs, names, IPs or SSIDs."""
from .const import DOMAIN
from .settings import AP_FIELDS,CENTRAL_FIELDS,values

async def async_get_config_entry_diagnostics(hass,entry):
    hub=hass.data.get(DOMAIN)
    central=bool(entry.data.get('central'))
    data={'version':'0.2.7','central':central,'settings':values(entry.options,CENTRAL_FIELDS if central else AP_FIELDS)}
    data["settings"].pop("dns_server", None)
    if hub is None: return data
    if central:
        data.update(configured_count=hub.configured_count,loaded_count=len(hub.aps),coverage_complete=hub.complete)
        from .name_diagnostics import snapshot
        data['name_resolution'] = snapshot(hub)
        data['ssh_interruptions_total'] = sum(ap.ssh.interruptions for ap in hub.aps.values())
    else:
        ap=hub.aps.get(entry.entry_id)
        if ap:
            data.update(online=ap.last_update_success,connection={**ap.monitor.snapshot(), **ap.ssh.snapshot()})
    return data
