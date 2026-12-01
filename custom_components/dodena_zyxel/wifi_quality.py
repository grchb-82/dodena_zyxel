"""Signal quality from fresh, valid station observations (not throughput)."""
import math
from .settings import fresh_limit

WEAK_SECONDS = 300
MAX_GAP = 90
SPECS = [('weak_clients', 'Persistently weak WLAN clients', None, 'wifi-strength-alert-outline')]


def signal(station):
    try:
        value = float(station.get('RSSI dBm'))
        return value if math.isfinite(value) and -127 <= value < 0 else None
    except (TypeError, ValueError):
        return None


def grade(value):
    if value is None: return None
    if value >= -50: return 'excellent'
    if value >= -67: return 'good'
    if value >= -75: return 'fair'
    if value >= -85: return 'poor'
    return 'critical'


class QualityMonitor:
    def __init__(self):
        self.records = {}

    def observe(self, hub, seen):
        # Incomplete coverage may hide another association; do not accumulate weakness across it.
        if not getattr(hub, "complete", True):
            self.records.clear()
            return
        # Missing or ambiguous observations interrupt evidence of continuous weakness.
        for mac in list(self.records):
            if mac not in seen or len(seen[mac]) != 1:
                del self.records[mac]
        for mac, candidates in seen.items():
            if len(candidates) != 1: continue
            ap, station = candidates[0]
            value = signal(station)
            sample = ap.sample
            ap_id = ap.entry.entry_id
            prev = self.records.get(mac)
            if value is None:
                self.records.pop(mac, None)
                continue
            if prev and prev['ap_id'] == ap_id and sample <= prev['sample']:
                continue
            weak = value < getattr(hub,"settings",{}).get("weak_dbm",-75)
            start = sample if weak else None
            if (weak and prev and prev['ap_id'] == ap_id and prev['start'] is not None
                    and 0 < sample - prev['sample'] <= fresh_limit(ap)):
                start = prev['start']
            elapsed = int(sample-start) if start is not None else 0
            self.records[mac] = {'ap_id':ap_id, 'sample':sample, 'start':start,
                                 'quality':grade(value), 'weak_seconds':elapsed,
                                 'persistently_weak':elapsed >= getattr(hub,"settings",{}).get("weak_seconds",WEAK_SECONDS)}


def details(hub, mac):
    monitor = getattr(hub, 'quality', None)
    record = monitor.records.get(mac) if monitor else None
    return {k:record[k] if record else None for k in ('quality','weak_seconds','persistently_weak')}


def snapshot(hub, complete):
    monitor = getattr(hub, 'quality', None)
    observed = [mac for mac,c in hub.clients.items() if c.get('observed') and c.get('state') is True]
    values = [details(hub, mac) for mac in observed]
    valid = complete and monitor is not None and all(v['quality'] is not None for v in values)
    return {'weak_clients':sum(v['persistently_weak'] is True for v in values) if valid else None,
            'quality_coverage_complete':bool(valid)}
