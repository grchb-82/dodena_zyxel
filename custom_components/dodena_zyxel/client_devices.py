"""Keep physical client records under their observed AP, trackers in central."""
import logging
from .const import DOMAIN
from .network import tracker_mac
from .name_resolver import label
from .registry_access import device_entries, pairs

_LOGGER = logging.getLogger(__name__)


def client_identity(device):
    """Identify only an unambiguous MAC on a DODENA-owned device."""
    macs = {mac for domain, value in pairs(device.identifiers)
            if domain == DOMAIN and (mac := tracker_mac(value))}
    macs.update(mac for kind, value in pairs(device.connections)
                if kind == 'mac' and (mac := tracker_mac(value)))
    return next(iter(macs)) if len(macs) == 1 else None


def reconcile(hass, hub):
    from homeassistant.helpers import device_registry as dr, entity_registry as er
    registry = dr.async_get(hass)
    entities = er.async_get(hass)
    entries = {e.entry_id for e in hass.config_entries.async_entries(DOMAIN)
               if not e.data.get('central')}
    by_mac = {}
    for device in list(device_entries(registry)):
        if device.config_entry_id not in entries:
            continue
        mac = client_identity(device)
        if mac:
            by_mac.setdefault(mac, []).append(device)
    for mac, client in hub.clients.items():
        if not client.get('observed') or not client.get('state'):
            continue
        target = client.get('ap_id')
        if target not in hub.aps or target not in entries:
            continue
        # Never move an old device which still owns entities. In particular,
        # do not touch devices belonging to other integrations.
        candidates = by_mac.get(mac, [])
        if any(er.async_entries_for_device(entities, d.id, include_disabled_entities=True)
               for d in candidates):
            continue
        ap = hub.aps[target]
        parent = registry.async_get_device_by_identifier((DOMAIN, ap.entry.unique_id), target)
        if parent is None:
            continue
        try:
            if candidates:
                # Prefer an existing target record, else preserve its ID by moving it.
                device = min(candidates, key=lambda d: (d.config_entry_id != target, d.id))
                if device.config_entry_id != target or device.via_device_id != parent.id:
                    registry.async_update_device(device.id, new_config_entry_id=target,
                                                 new_config_subentry_id=None, via_device_id=parent.id)
                name = label(hub, mac)
                if mac in getattr(hub, "names", {}) and getattr(device, "name", None) != name and not getattr(device, "name_by_user", None):
                    registry.async_update_device(device.id, name=name)
                # Do not delete duplicates automatically: user metadata may exist.
            else:
                registry.async_get_or_create(config_entry_id=target,
                    identifiers={(DOMAIN, 'client_'+mac)}, name=label(hub, mac),
                    manufacturer='DODENA', model='WLAN Client', via_device_id=parent.id)
        except Exception:
            _LOGGER.exception('Could not reconcile WLAN client device %s', mac)


def ap_clients(hub, ap_id):
    return [dict(c['station'], access_point=c['ap'], device_name=label(hub, mac))
            for mac, c in sorted(hub.clients.items())
            if c.get('observed') and c.get('state') is True and c.get('ap_id') == ap_id]
