"""Current, unambiguous client association metadata; no extra network requests."""
from ipaddress import ip_address
from .wifi_quality import signal


def text(value):
    if not isinstance(value, str) or not value.strip() or value.strip().lower() in {'n/a', '-', 'unknown', 'none'}:
        return None
    return value.strip()[:255]


def ipv4(value):
    if not isinstance(value, str):
        return None
    try:
        ip = ip_address(value.strip())
        return str(ip) if ip.version == 4 and not ip.is_unspecified and not ip.is_multicast else None
    except (ValueError, TypeError):
        return None


def values(hub, mac):
    result = {'mac_address': mac}
    client = hub.clients.get(mac, {})
    if not client.get('observed') or client.get('state') is not True or len(client.get('candidates', [])) != 1:
        return result
    station = client.get('station', {})
    ap = getattr(hub, 'aps', {}).get(client.get('ap_id'))
    slot = station.get('Slot')
    channel = (getattr(ap, 'data', None) or {}).get(f'w{slot}_channel') if slot in ('1', '2') else None
    result.update(signal_strength=signal(station), connected_ap=text(client.get('ap')),
                  ssid=text(station.get('SSID')), frequency_band=text(station.get('Band')),
                  ipv4_address=ipv4(station.get('IPv4')), wifi_standard=text(station.get('Capability')),
                  wifi_channel=channel if isinstance(channel, int) and not isinstance(channel, bool) and 1 <= channel <= 233 else None,
                  association_since=text(station.get('Time')))
    return result


def decimal_separator(hass):
    language = getattr(getattr(hass, 'config', None), 'language', 'en') or 'en'
    return ',' if language.lower().split('-')[0] == 'de' else '.'
