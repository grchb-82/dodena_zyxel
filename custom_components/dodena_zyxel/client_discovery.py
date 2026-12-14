"""First detections since discovery monitoring was introduced (v0.2.6)."""
from datetime import datetime, timedelta, timezone
from ipaddress import IPv4Address

SPECS = (
    ('last_new_client', 'account-plus-outline'),
    ('last_new_client_time', 'clock-outline'),
    ('last_new_client_mac', 'fingerprint'),
    ('last_new_client_ip', 'ip-network-outline'),
    ('last_new_client_ap', 'access-point'),
    ('new_clients_24h', 'account-multiple-plus-outline'),
    ('new_clients_7d', 'account-multiple-plus-outline'),
)


def text(value):
    """Keep state values bounded and reject control characters."""
    if isinstance(value, str) and value.strip() and not any(ord(c) < 32 or ord(c) == 127 for c in value):
        return value.strip()[:128]
    return None


def ipv4(value):
    if not isinstance(value, str):
        return None
    try:
        address = IPv4Address(value)
        return str(address) if not address.is_unspecified else None
    except ValueError:
        return None


def metadata(candidates):
    """Record the AP and IP from the earliest available sample, not a later roam."""
    ap, station = min(candidates, key=lambda pair: (
        pair[0].sample, str(getattr(getattr(pair[0], 'entry', None), 'entry_id', ''))))
    return {'ap': text(getattr(getattr(ap, 'entry', None), 'title', None)),
            'ip': ipv4(station.get('IPv4')), 'name': None}


def refresh_names(hub):
    """Persist last useful labels, including asynchronous DNS results."""
    history = getattr(hub, 'history', None)
    if history is None:
        return
    from .name_resolver import clean
    changed = False
    for mac, name in getattr(hub, 'names', {}).items():
        record = history.records.get(mac, {}).get('discovery')
        name = text(clean(name, filter_generic=False))
        if record is not None and name and record.get('name') != name:
            record['name'] = name
            changed = True
    if changed:
        history.save_later()


def snapshot(hub, now=None):
    """Count immutable discoveries, irrespective of the mutable known flag."""
    now = now if now is not None else datetime.now(timezone.utc)
    history = getattr(hub, 'history', None)
    ready = bool(history and history.baseline)
    result = dict.fromkeys(key for key, _ in SPECS)
    if not ready:
        return result
    latest = None
    day = week = 0
    for mac, record in history.records.items():
        discovery = record.get('discovery')
        if discovery is None:
            continue
        stamp = datetime.fromisoformat(record['first_seen'])
        if latest is None or (stamp, mac) > (latest[0], latest[1]):
            latest = (stamp, mac, discovery)
        age = now - stamp
        if timedelta(0) <= age < timedelta(days=7):
            week += 1
            if age < timedelta(days=1):
                day += 1
    result.update(new_clients_24h=day, new_clients_7d=week)
    if latest:
        stamp, mac, discovery = latest
        from .name_resolver import clean
        name = text(clean(getattr(hub, 'names', {}).get(mac), filter_generic=False))
        result.update(last_new_client=name or discovery.get('name') or mac,
                      last_new_client_time=stamp, last_new_client_mac=mac,
                      last_new_client_ip=discovery.get('ip'),
                      last_new_client_ap=discovery.get('ap'))
    return result


def sensors(hub):
    from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
    from homeassistant.core import callback
    from .sensor import NetworkSensor

    class DiscoverySensor(NetworkSensor):
        def __init__(self, key, icon):
            super().__init__(hub, key, None, None, icon)
            del self._attr_name
            self._attr_translation_key = key
            if key == 'last_new_client_time':
                self._attr_device_class = SensorDeviceClass.TIMESTAMP
            if key.startswith('new_clients_'):
                self._attr_state_class = SensorStateClass.MEASUREMENT

        @property
        def native_value(self):
            return snapshot(self.hub)[self.key]

        @property
        def extra_state_attributes(self):
            return None

        async def async_added_to_hass(self):
            await super().async_added_to_hass()
            if self.key.startswith('new_clients_'):
                from homeassistant.helpers.event import async_track_time_interval

                @callback
                def tick(_now):
                    self.async_write_ha_state()

                self.async_on_remove(async_track_time_interval(
                    self.hass, tick, timedelta(minutes=1)))

    return [DiscoverySensor(key, icon) for key, icon in SPECS]
