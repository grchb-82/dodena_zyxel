"""Persistent last good DNS names, bound to MAC and IP."""
import logging
from .const import DOMAIN
from .dns_resolver import local_ip

_LOGGER = logging.getLogger(__name__)

class NameCache:
    def __init__(self):
        self.records = {}
        self.store = None
        self.pending = False

    async def load(self, hass, clean, mac_key):
        from homeassistant.helpers.storage import Store
        self.store = Store(hass, 1, DOMAIN + '.names')
        data = await self.store.async_load()
        self.records = {}
        if isinstance(data, dict):
            for mac, record in data.items():
                if mac_key(mac) != mac or not isinstance(record, dict):
                    continue
                name = clean(record.get('name'), False)
                ip = local_ip(record.get('ip'))
                if ip:
                    self.records[mac] = {'name': name, 'ip': ip}

    def get(self, mac, ip):
        record = self.records.get(mac, {})
        return record.get('name') if record.get('ip') == ip else None

    def last_ip(self, mac):
        return self.records.get(mac, {}).get('ip')

    def remember(self, mac, ip):
        if self.last_ip(mac) != ip:
            self.put(mac, ip, None)

    def put(self, mac, ip, name):
        record = {'ip': ip, 'name': name}
        if self.records.get(mac) == record:
            return
        self.records[mac] = record
        if self.store and not self.pending:
            self.pending = True
            try:
                self.store.async_delay_save(self.snapshot, 10)
            except Exception as exc:
                # Keep in-memory resolution usable even if persistence fails.
                self.pending = False
                self.store = None
                _LOGGER.warning("DNS cache persistence unavailable (%s)", type(exc).__name__)

    def snapshot(self):
        self.pending = False
        return dict(self.records)

    async def close(self):
        if self.store:
            store, self.store = self.store, None
            await store.async_save(self.snapshot())
