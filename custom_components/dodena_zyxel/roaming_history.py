"""Bounded persistent history of observed AP changes, not protocol-level roaming."""
from datetime import datetime, timezone, timedelta
from .const import DOMAIN

DAYS = 30
LIMIT = 1000
SPECS = [('roaming_24h','Observed AP changes (24h)',None,'swap-horizontal')]


class RoamingHistory:
    def __init__(self, days=DAYS, limit=LIMIT):
        self.days=days
        self.limit=limit
        self.events = []
        self.previous = {}
        self.store = None
        self.pending = False
        self.truncated_at = None

    async def load(self, hass):
        from homeassistant.helpers.storage import Store
        self.store = Store(hass, 1, DOMAIN+'.roaming_history')
        from .storage_validation import roaming
        self.events, self.truncated_at = roaming(await self.store.async_load())
        if self.prune(datetime.now(timezone.utc)): self.save_later()

    def prune(self, wall):
        cutoff = (wall-timedelta(days=self.days)).isoformat()
        old = len(self.events)
        self.events = [e for e in self.events if e['time'] >= cutoff]
        if len(self.events) > self.limit:
            self.truncated_at = self.events[-self.limit-1]['time']
            self.events = self.events[-self.limit:]
        return old != len(self.events)

    def save_data(self):
        self.pending = False
        return {'events':self.events, 'truncated_at':self.truncated_at}

    def save_later(self):
        if self.store is not None and not self.pending:
            self.pending = True
            self.store.async_delay_save(self.save_data, 10)

    async def close(self):
        if self.store is not None:
            store, self.store = self.store, None
            await store.async_save(self.save_data())

    def observe(self, hub, seen, wall):
        dirty = self.prune(wall)
        if not hub.complete:
            self.previous.clear()
        else:
            for mac in list(self.previous):
                if mac not in seen: del self.previous[mac]
            for mac, candidates in seen.items():
                # During overlap, keep the last unambiguous observation.
                if len(candidates) != 1:
                    prior = self.previous.get(mac)
                    if prior:
                        for candidate, _ in candidates:
                            if candidate.entry.entry_id == prior['id']:
                                prior['sample'] = max(prior['sample'], candidate.sample)
                    continue
                ap, station = candidates[0]
                ap_id = ap.entry.entry_id
                previous = self.previous.get(mac)
                if previous and previous['id'] != ap_id:
                    source = hub.aps.get(previous['id'])
                    # Require fresh source evidence that the client has left,
                    # and a destination sample not older than the last source sighting.
                    if (source is not None and source.sample > previous['sample']
                            and ap.sample >= previous['sample']):
                        self.events.append({'mac':mac, 'time':wall.isoformat(),
                            'from_ap':previous['name'], 'to_ap':ap.entry.title,
                            'from_ap_id':previous['id'], 'to_ap_id':ap_id,
                            'ssid':station.get('SSID')})
                        dirty = True
                    else:
                        # Wait for fresh evidence instead of consuming the change.
                        if source is not None: continue
                self.previous[mac] = {'id':ap_id,'name':ap.entry.title,'sample':ap.sample}
        if dirty:
            self.prune(wall)
            self.save_later()


def recent(hub, mac=None, limit=10):
    history = getattr(hub,'roam_history',None)
    if history is None: return []
    from .name_resolver import label
    return [dict(e, name=label(hub,e['mac'])) for e in reversed(history.events) if mac is None or e['mac']==mac][:limit]


def snapshot(hub):
    history = getattr(hub,'roam_history',None)
    cutoff = (datetime.now(timezone.utc)-timedelta(hours=24)).isoformat()
    return {'roaming_24h':sum(e['time']>=cutoff for e in history.events) if history is not None and not (history.truncated_at and history.truncated_at >= cutoff) else None}


async def setup(hass, hub):
    from .wifi_quality import QualityMonitor
    settings=getattr(hub,"settings",{})
    history = RoamingHistory(settings.get("roaming_days",DAYS),settings.get("roaming_limit",LIMIT))
    await history.load(hass)
    hub.roam_history = history
    hub.quality = QualityMonitor()


async def unload(hub):
    history = getattr(hub,'roam_history',None)
    hub.roam_history = None
    hub.quality = None
    if history is not None: await history.close()


def publish(hub, seen):
    history = getattr(hub,'roam_history',None)
    quality = getattr(hub,'quality',None)
    if history is not None: history.observe(hub, seen, datetime.now(timezone.utc))
    if quality is not None: quality.observe(hub, seen)
