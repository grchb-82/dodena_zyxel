"""Shared network metrics and registry identity."""
from collections import Counter
import re
from .const import DOMAIN
from .settings import fresh_limit
NETWORK_ID='network_overview'
DEVICE_INFO={'identifiers':{(DOMAIN,NETWORK_ID)},'name':'DODENA Zyxel – Zentrale','manufacturer':'DODENA','model':'WLAN Network'}

def snapshot(hub):
    aps=list(hub.aps.values())
    online=[a for a in aps if a.last_update_success and a.data]
    complete=bool(aps) and getattr(hub,'complete',False)
    clients=[c for c in hub.clients.values() if c['state'] is True and c.get('observed',False)]
    ssids=Counter(c['station'].get('SSID') or 'Unknown' for c in clients)
    bands=Counter(c['station'].get('Band') for c in clients)
    total=max(len(aps),getattr(hub,'configured_count',0))
    result={'aps':total,'online':len(online),'offline':total-len(online), 'clients':len(clients) if complete else None,'band24':bands['2.4GHz'] if complete else None,'band5':bands['5GHz'] if complete else None,'ssids':len(ssids) if complete else None,'ssid_counts':dict(ssids),'roaming':getattr(hub,'roaming',0),'complete':complete}
    for direction in ('rx','tx'):
        key=f'eth_{direction}_rate'
        result[direction]=sum(a.data[key] for a in online) if len(online)==total and aps and all(key in a.data for a in online) else None
    from .client_history import counts
    result.update(counts(hub, [mac for mac,c in hub.clients.items() if c['state'] is True and c.get('observed')], complete))
    from . import wifi_quality, roaming_history
    result.update(wifi_quality.snapshot(hub, complete))
    result.update(roaming_history.snapshot(hub))
    return result


def tracker_mac(unique_id):
    mac=unique_id.removeprefix('client_').lower()
    return mac if re.fullmatch(r'(?:[0-9a-f]{2}:){5}[0-9a-f]{2}',mac) else None


def dashboard_data(hub):
    """Single dashboard contract, independent of entity IDs and tracker activation."""
    import time
    from .name_resolver import label
    from .client_history import details
    from .wifi_quality import details as quality_details
    from .roaming_history import recent
    from .traffic_monitor import details as traffic_details
    data = snapshot(hub)
    clients = []
    ssids = {}
    for mac, c in sorted(hub.clients.items()):
        if not c.get('observed') or c.get('state') is not True:
            continue
        station = c['station']
        ssid = station.get('SSID') or 'Unknown'
        band = station.get('Band') or 'Unknown'
        row = ssids.setdefault(ssid, {'total':0, '2.4GHz':0, '5GHz':0, 'other':0})
        row['total'] += 1
        row[band if band in ('2.4GHz','5GHz') else 'other'] += 1
        clients.append({'mac':mac, 'name':label(hub,mac), 'ssid':ssid, 'band':band,
                        'ap_id':c.get('ap_id'), 'access_point':c.get('ap'),
                        'signal_dbm':station.get('RSSI dBm'), 'ip':station.get('IPv4'),
                        'tx_rate':station.get('TxRate'), 'rx_rate':station.get('RxRate'), **details(hub,mac), **quality_details(hub,mac),
                        'traffic':traffic_details(hub,mac), 'traffic_device_id':getattr(getattr(hub,'traffic',None),'device_ids',{}).get(mac),
                        'roaming_history':recent(hub,mac,limit=5)})
    aps=[]
    for key, ap in hub.aps.items():
        online=bool(ap.last_update_success and ap.data and time.monotonic()-ap.sample<=fresh_limit(ap))
        aps.append({'id':key, 'name':ap.entry.title, 'serial':ap.entry.unique_id,
                    'online':online, 'clients':sum(c['ap_id']==key for c in clients) if online and ap.data.get('clients_valid') else None,
                    'metrics':{k:ap.data.get(k) for k in ('cpu','ram','uptime','eth_speed','eth_rx_rate','eth_tx_rate','w1_channel','w1_width','w1_load','w1_clients','w2_channel','w2_width','w2_load','w2_clients','cloud')} if online else {}})
    return {**data,'access_points':aps,'ssid_bands':ssids,'client_list':clients,'roaming_history':recent(hub,limit=20)}
