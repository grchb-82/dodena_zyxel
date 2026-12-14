"""Persistent MAC inventory. Recognition is not authentication or trust."""
from datetime import datetime, timezone, timedelta
from .const import DOMAIN

EVENT = DOMAIN + '_new_client'
SERVICE = 'set_client_known'
SPECS = [('known_clients','Known WLAN clients',None,'account-check'),
         ('unknown_clients','Unknown WLAN clients',None,'account-question')]

class ClientHistory:
    def __init__(self):
        self.records = {}
        self.baseline = False
        self.store = None
        self.samples = {}
        self.pending = False

    async def load(self, hass, existing):
        from homeassistant.helpers.storage import Store
        self.store = Store(hass, 1, DOMAIN + '.client_history')
        from .storage_validation import inventory
        self.records, self.baseline = inventory(await self.store.async_load())
        self.samples = {}
        # Registry entries are already known even if the inventory is incomplete.
        for mac in existing:
            self.records.setdefault(mac, {'known': True, 'first_seen': None, 'last_seen': None})
        self.save_later()

    def data(self):
        return {'baseline': self.baseline, 'records': self.records}

    def save_later(self):
        if self.store is not None and not self.pending:
            self.pending = True
            self.store.async_delay_save(self.save_data, 10)

    def save_data(self):
        self.pending = False
        return self.data()

    async def close(self):
        if self.store is not None:
            store, self.store = self.store, None
            await store.async_save(self.data())
            self.pending = False

    def observe(self, seen, complete, now, wall):
        """Only valid AP samples; do not refresh time for cached samples."""
        new = []
        dirty = False
        for mac, candidates in seen.items():
            sample = max(ap.sample for ap, _ in candidates)
            if sample <= self.samples.get(mac, float('-inf')):
                continue
            self.samples[mac] = sample
            stamp = (wall - timedelta(seconds=max(0, now-sample))).isoformat()
            if mac not in self.records:
                self.records[mac] = {'known': not self.baseline, 'first_seen': stamp, 'last_seen': stamp}
                if self.baseline:
                    from .client_discovery import metadata
                    first_sample = min(ap.sample for ap, _ in candidates)
                    self.records[mac]['first_seen'] = (wall - timedelta(
                        seconds=max(0, now-first_sample))).isoformat()
                    self.records[mac]['discovery'] = metadata(candidates)
                    new.append(mac)
            else:
                r = self.records[mac]
                if r['first_seen'] is None:
                    r['first_seen'] = stamp
                if r['last_seen'] is None or stamp > r['last_seen']:
                    r['last_seen'] = stamp
            dirty = True
        if complete and not self.baseline:
            self.baseline = True
            dirty = True
        if dirty:
            self.save_later()
        return new

    def set_known(self, mac, known):
        if mac not in self.records:
            return False
        self.records[mac]['known'] = known
        self.save_later()
        return True


def details(hub, mac):
    history = getattr(hub, 'history', None)
    r = history.records.get(mac, {}) if history else {}
    return {'known': r.get('known'), 'first_seen': r.get('first_seen'), 'last_seen': r.get('last_seen')}


def counts(hub, clients, complete):
    history = getattr(hub, 'history', None)
    ready = bool(history and history.baseline)
    known = sum(details(hub, mac)['known'] is True for mac in clients)
    unknown = sum(details(hub, mac)['known'] is False for mac in clients)
    valid = ready and complete and known + unknown == len(clients)
    return {'known_clients': known if valid else None, 'unknown_clients': unknown if valid else None,
            'inventory_ready': ready}


async def setup(hass, hub):
    import voluptuous as vol
    from homeassistant.helpers.service import async_register_admin_service
    from homeassistant.exceptions import HomeAssistantError
    from .name_resolver import mac_key
    history = ClientHistory()
    await history.load(hass, hub.tracker_ids)
    hub.history = history

    async def set_known(call):
        mac = mac_key(call.data['mac'])
        if not history.set_known(mac, call.data['known']):
            raise HomeAssistantError('Unknown MAC in DODENA client inventory')
        hub.update(hass)

    async_register_admin_service(hass, DOMAIN, SERVICE, set_known,
                                 schema=vol.Schema({vol.Required('mac'): str, vol.Required('known'): bool}))


async def unload(hass, hub):
    hass.services.async_remove(DOMAIN, SERVICE)
    history = hub.history
    hub.history = None
    await history.close()


def publish(hass, hub, seen, now):
    history = getattr(hub, 'history', None)
    if history is None:
        return
    new=history.observe(seen, hub.complete, now, datetime.now(timezone.utc))
    from .client_discovery import refresh_names
    refresh_names(hub)
    if not getattr(hub,"settings",{}).get("new_client_events",True):
        return
    for mac in new:
        from .name_resolver import label
        c = hub.clients[mac]
        hass.bus.async_fire(EVENT, {'mac': mac, 'name': label(hub, mac), 'ssid': c['station'].get('SSID'),
                                   'access_point': c['ap'], 'ip': c['station'].get('IPv4'), **details(hub, mac)})
