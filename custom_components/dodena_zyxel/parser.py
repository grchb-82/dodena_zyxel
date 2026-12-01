import re
from .const import FAST, SLOW, NTP

def parse_clients(s):
    clients = []
    for block in re.split(r'(?im)^\s*index:\s*\d+\s*$', s)[1:]:
        fields = {}
        for line in block.splitlines():
            if ':' in line:
                key, value = line.strip().split(':', 1)
                fields[key] = value.strip()
        if re.fullmatch(r'(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}', fields.get('MAC', '')):
            fields['MAC'] = fields['MAC'].lower()
            clients.append(fields)
    return clients


def parse(raw):
    out = {}
    def field(cmd, key, pattern, cast=str):
        m = re.search(pattern, raw.get(cmd,''), re.M|re.I)
        if m: out[key] = cast(m[1].strip())
    for key, pattern in [('model',r'^model\s*:\s*(.+)$'),('firmware',r'^firmware version\s*:\s*(.+)$'),('build',r'^build date\s*:\s*(.+)$')]: field(SLOW[0],key,pattern)
    field(SLOW[1],'serial',r'^serial number:\s*(\S+)')
    m = re.search(r'system uptime:\s*(\d+) days? (\d+):(\d+):(\d+)',raw.get(SLOW[2],''))
    if m: out['uptime'] = sum(int(v)*f for v,f in zip(m.groups(),(86400,3600,60,1)))
    for key, suffix in [('cpu',''),('cpu_1',' for 1 min'),('cpu_5',' for 5 min')]: field(SLOW[3],key,rf'^CPU utilization{suffix}:\s*(\d+)',int)
    field(SLOW[4],'ram',r'memory usage:\s*(\d+)',int)
    field(SLOW[5],'ram_size',r'ram size:\s*(\d+)',int)
    if SLOW[6] in raw: out['cloud'] = 'successfully connected to the Nebula' in raw[SLOW[6]]
    field(SLOW[7],'claim',r'Nebula Claim status\s*:\s*(\w+)',lambda x:x.lower()=='success')
    field(NTP,'ntp',r'Nebula NTP status\s*:\s*(\w+)',lambda x:x.lower()=='success')
    field(SLOW[8],'power',r'Power Mode:\s*(.+)')
    if FAST[0] in raw: out['clients'] = parse_clients(raw[FAST[0]])
    for slot in (1,2):
        prefix=f'w{slot}_'
        field(FAST[1],prefix+'clients',rf'^Slot{slot}:\s*(\d+)',int)
        field(FAST[2],prefix+'channel',rf'^Slot{slot}:\s*(\d+)',int)
        field(FAST[2],prefix+'width',rf'^Slot{slot}:\s*\d+\s*\((\d+) MHz',int)
        block=re.search(rf'^Slot:\s*{slot}\s*\n(.*?)(?=^Slot:|^Router>|\Z)',raw.get(FAST[3],''),re.M|re.S)
        if block:
            for key,label in [('rx_packets','ReceivedPktCount'),('tx_packets','TransmittedPktCount'),('rx_bytes','wlanReceivedByte'),('tx_bytes','wlanTransmittedByte'),('retry','RetryCount'),('fcs','FCSErrorCount'),('power','TxPower'),('load','Channel Utilization')]:
                m=re.search(rf'^\s*{label}:\s*(\d+)',block[1],re.M)
                if m: out[prefix+key]=int(m[1])
    m=re.search(r'^1\s+(\d+)M/(\S+)\s+((?:\d+\s+){7}\d+:\d+:\d+\s+\d+\s+\d+\s+\d+)',raw.get(FAST[4],''),re.M)
    if m:
        out['eth_speed']=int(m[1]); out['eth_duplex']=m[2]
        for key,v in zip(('tx_packets','rx_packets','tx_bcast','rx_bcast','collisions','tx_rate','rx_rate','uptime','pvid','tx_bytes','rx_bytes'),m[3].split()):
            out['eth_'+key]=sum(int(x)*f for x,f in zip(v.split(':'),(3600,60,1))) if key=='uptime' else int(v)*8/1e6 if key.endswith('_rate') else int(v)
    return out

def valid_clients(data):
    return 'clients' in data and all(k in data for k in ('w1_clients','w2_clients')) and len(data['clients'])==data['w1_clients']+data['w2_clients'] and all(sum(c.get('Slot')==str(slot) for c in data['clients'])==data[f'w{slot}_clients'] for slot in (1,2))
