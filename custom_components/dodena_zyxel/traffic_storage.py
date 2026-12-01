"""Persist only accumulated byte deltas, never reuse pre-restart baselines."""
from .const import DOMAIN
from .network import tracker_mac

class TrafficStorage:
    def __init__(self):
        self.totals = {}; self.store = None; self.pending = False

    async def load(self, hass):
        from homeassistant.helpers.storage import Store
        self.store = Store(hass, 1, DOMAIN + '.traffic')
        data = await self.store.async_load()
        if data is not None and not isinstance(data, dict):
            raise ValueError("Invalid traffic storage")
        if isinstance(data, dict):
            for mac, pair in data.items():
                if isinstance(mac,str) and tracker_mac(mac) == mac and isinstance(pair, list) and len(pair) == 2 and all(type(x) is int and x >= 0 for x in pair):
                    self.totals[mac] = pair
                else:
                    raise ValueError("Invalid traffic total record")

    def payload(self):
        self.pending = False
        return {mac: list(pair) for mac, pair in self.totals.items()}

    def dirty(self):
        if self.store and not self.pending:
            self.pending = True
            self.store.async_delay_save(self.payload, 10)

    async def close(self):
        if self.store:
            await self.store.async_save(self.payload())
            self.store = None
