"""One baseline per MAC; discard ambiguous and discontinuous intervals."""
import logging
from .traffic_storage import TrafficStorage
_LOGGER = logging.getLogger(__name__)

class TrafficMonitor:
    def __init__(self):
        self.storage = TrafficStorage(); self.base = {}; self.current = {}; self.last = {}; self.device_ids = {}

    def update(self, hub, seen):
        for mac, c in hub.clients.items():
            candidates = seen.get(mac, [])
            if not c.get('observed') or c.get('state') is not True or len(candidates) != 1:
                self.base.pop(mac, None)
                self.current[mac] = {'downstream': 0., 'upstream': 0.} if c.get('state') is False and hub.complete else {}
                continue
            ap, station = candidates[0]
            try:
                slot = int(station['Slot'])
                sample = ap.data['traffic_tables'][slot]
                row = sample['rows'][mac]
                stamp = sample['time']
            except (KeyError, TypeError, ValueError):
                self.base.pop(mac, None); self.current[mac] = {}; continue
            if stamp <= self.last.get(mac, -1):
                continue
            self.last[mac] = stamp
            # AID and association timestamp also detect same-AP reconnects.
            identity = (c['ap_id'], slot, row['aid'], station.get('Time'), ap.data.get('ssh_generation'))
            old = self.base.get(mac)
            self.base[mac] = (identity, stamp, row['tx'], row['rx'], ap.data.get('uptime'), ap.data.get('eth_uptime'))
            values = {'tx_rate': row['tx_rate'], 'rx_rate': row['rx_rate']}
            self.current[mac] = values
            if mac not in self.storage.totals:
                self.storage.totals[mac] = [0, 0]; self.storage.dirty()
            if not old or old[0] != identity:
                continue
            dt = stamp-old[1]
            if not 0 < dt <= max(90, 3*getattr(ap,'poll_seconds',30)):
                continue
            if old[4] is not None and ap.data.get('uptime') is not None and ap.data['uptime'] < old[4]:
                continue
            if old[5] is not None and ap.data.get('eth_uptime') is not None and ap.data['eth_uptime'] < old[5]:
                continue
            dx, ux = row['tx']-old[2], row['rx']-old[3]
            # Unknown counter width: discard resets/wraps rather than invent bytes.
            if min(dx, ux) < 0 or max(dx, ux)*8/dt > 2.5e9:
                continue
            values.update(downstream=dx*8/dt/1e6, upstream=ux*8/dt/1e6)
            totals = self.storage.totals[mac]
            totals[0] += dx; totals[1] += ux
            if dx or ux: self.storage.dirty()

    def values(self, mac):
        totals = self.storage.totals.get(mac)
        return {**self.current.get(mac, {}), **({'download_total': totals[0], 'upload_total': totals[1]} if totals is not None else {})}

async def setup(hass, hub):
    hub.traffic = TrafficMonitor() if hub.settings.get('client_traffic', True) else None
    if hub.traffic:
        try: await hub.traffic.storage.load(hass)
        except Exception:
            hub.traffic = None
            _LOGGER.exception('Could not load traffic totals; traffic disabled until reload to protect history')

async def unload(hub):
    monitor = getattr(hub, 'traffic', None)
    hub.traffic = None
    if monitor:
        try: await monitor.storage.close()
        except Exception: _LOGGER.exception('Could not save traffic totals')

def publish(hub, seen):
    monitor = getattr(hub, 'traffic', None)
    if monitor:
        try: monitor.update(hub, seen)
        except Exception:
            monitor.base.clear(); monitor.current.clear()
            _LOGGER.exception('Client traffic sample rejected')

def details(hub, mac):
    monitor = getattr(hub, 'traffic', None)
    return monitor.values(mac) if monitor else {}
