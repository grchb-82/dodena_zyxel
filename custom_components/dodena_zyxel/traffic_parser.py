"""Parse the NWA50AX per-station table, not the PHY-rate counters."""
import re

COMMANDS = tuple(f'show wlan slot{i} list all sta' for i in (1, 2))
MAC = re.compile(r'(?:[0-9a-f]{2}:){5}[0-9a-f]{2}', re.I)
HEADER = 'ADDR AID CHAN TXRATE RXRATE RSSI IDLE VLAN TX RX CHMODE IPv4'.split()

def parse_table(text, slot):
    if not any(line.split()[:12] == HEADER for line in text.splitlines()):
        # An empty or unsupported reply is not a valid zero-traffic sample.
        raise ValueError('Missing station table header')
    rows = {}
    for line in text.splitlines():
        p = line.split()
        if not p or not MAC.fullmatch(p[0]):
            continue
        if len(p) < 12:
            raise ValueError('Truncated station row')
        mac = p[0].lower()
        if mac in rows:
            raise ValueError('Ambiguous station row')
        tx, rx = int(p[8]), int(p[9])
        if not (0 <= tx < 2**64 and 0 <= rx < 2**64):
            raise ValueError('Invalid byte counters')
        def rate(v):
            m = re.fullmatch(r'(\d+(?:\.\d+)?)M', v)
            return float(m[1]) if m else None
        rows[mac] = dict(slot=slot, aid=int(p[1]), tx=tx, rx=rx,
                         tx_rate=rate(p[3]), rx_rate=rate(p[4]))
    return rows

async def collect(ssh):
    """Keep optional CLI errors isolated from the existing AP polling."""
    import time
    result = {}
    for slot, cmd in enumerate(COMMANDS, 1):
        try:
            raw = await ssh.run([cmd])
            rows = parse_table(raw[cmd], slot)
            result[slot] = {'time': time.monotonic(), 'rows': rows}
        except Exception:
            # Never reuse stale optional counters after a failed read.
            continue
    return result
