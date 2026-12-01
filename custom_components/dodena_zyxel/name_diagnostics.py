"""Name-specific diagnostics; independent of network statistics."""
from collections import Counter
from .dns_resolver import local_ip

SPECS = (
    ('dns_success', 'check-circle-outline'),
    ('dns_failed', 'alert-circle-outline'),
    ('dns_no_ip', 'ip-network-outline'),
    ('dns_last_lookup', 'clock-outline'),
)


def details(hub, mac):
    resolver = getattr(hub, 'name_resolver', None)
    return dict(resolver.details.get(mac, {})) if resolver else {}


def snapshot(hub):
    resolver = getattr(hub, 'name_resolver', None)
    current = [mac for mac, client in hub.clients.items()
               if client.get('observed') and client.get('state') is True]
    counts = Counter(details(hub, mac).get('dns_status', 'not_attempted') for mac in current)
    return {'dns_success': counts['success'], 'dns_failed': counts['failed'],
            'dns_no_ip': sum(not local_ip(hub.clients[mac].get('station', {}).get('IPv4')) for mac in current), 'dns_last_lookup': resolver.last_lookup if resolver else None,
            'registry_available': getattr(resolver, 'registry_ok', None),
            'status_counts': dict(counts), 'coverage_complete': getattr(hub, 'complete', False)}


def sensors(hub):
    from homeassistant.const import EntityCategory
    from homeassistant.components.sensor import SensorDeviceClass
    from .sensor import NetworkSensor
    from datetime import datetime

    class NameDiagnosticSensor(NetworkSensor):
        _attr_entity_category = EntityCategory.DIAGNOSTIC

        def __init__(self, key, icon):
            super().__init__(hub, key, None, None, icon)
            del self._attr_name  # Do not shadow HA entity-name translations.
            self._attr_translation_key = key
            if key == 'dns_last_lookup':
                self._attr_device_class = SensorDeviceClass.TIMESTAMP

        @property
        def native_value(self):
            value = snapshot(self.hub)[self.key]
            return datetime.fromisoformat(value) if self.key == 'dns_last_lookup' and value else value

        @property
        def extra_state_attributes(self):
            data = snapshot(self.hub)
            return {'coverage_complete': data['coverage_complete'], 'status_counts': data['status_counts'],
                    'registry_available': data['registry_available']}

    return [NameDiagnosticSensor(key, icon) for key, icon in SPECS]
