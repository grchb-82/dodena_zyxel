"""Native diagnostic sensors on the existing stable MAC-based detail device."""
from homeassistant.const import EntityCategory
from .traffic_sensor import TrafficSensor
from .client_detail_values import values

SPECS = (
    ('signal_strength', 'Signalstärke', 'signal'),
    ('connected_ap', 'Verbundener Access Point', 'router-wireless'),
    ('ssid', 'SSID', 'wifi'),
    ('frequency_band', 'Frequenzband', 'radio'),
    ('ipv4_address', 'IPv4-Adresse', 'ip-network'),
    ('mac_address', 'MAC-Adresse', 'fingerprint'),
    ('wifi_standard', 'WLAN-Standard', 'wifi'),
    ('wifi_channel', 'WLAN-Kanal', 'radio-tower'),
    ('association_since', 'Verbunden seit (AP-Zeit)', 'clock-outline'),
)


class ClientDetailSensor(TrafficSensor):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, hub, mac, spec, parent_id=None):
        self.hub, self.mac, self.parent_id = hub, mac, parent_id
        self.key, self._attr_name, icon = spec
        self._attr_unique_id = f'traffic_{mac}_{self.key}'
        self._attr_icon = 'mdi:' + icon
        if self.key == 'signal_strength':
            self._attr_native_unit_of_measurement = 'dBm'
            self._attr_device_class = 'signal_strength'
            self._attr_state_class = 'measurement'
            self._attr_suggested_display_precision = 0

    @property
    def native_value(self):
        return values(self.hub, self.mac).get(self.key)

    @property
    def extra_state_attributes(self):
        return {}


class CompactTrafficSensor(TrafficSensor):
    """Optional text-only view; numeric sensors remain the statistics source."""
    _attr_entity_registry_enabled_default = False

    def __init__(self, hub, mac, spec, parent_id=None):
        self.hub, self.mac, self.parent_id = hub, mac, parent_id
        self.key, name, self.unit, icon, _ = spec
        self._attr_name = name + ' (compact)'
        self._attr_unique_id = f'traffic_{mac}_{self.key}_compact'
        self._attr_icon = 'mdi:' + icon

    @property
    def native_value(self):
        from .traffic_monitor import details
        from .formatters import format_value
        from .client_detail_values import decimal_separator
        return format_value(details(self.hub, self.mac).get(self.key), self.unit,
                            decimal_separator(getattr(self, 'hass', None)))

    @property
    def extra_state_attributes(self):
        return {}
