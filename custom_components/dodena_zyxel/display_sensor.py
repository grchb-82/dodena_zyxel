"""Separate compact text states, preserving numeric entities and statistics."""
from homeassistant.components.sensor import SensorEntity
from .entity import Base
from .formatters import format_value


def decimal_separator(hass):
    language = getattr(getattr(hass, 'config', None), 'language', 'en') or 'en'
    return ',' if language.lower().split('-')[0] == 'de' else '.'


class CompactAPSensor(Base, SensorEntity):
    def __init__(self, ap, key, name, unit, icon):
        super().__init__(ap, key, name + ' (compact)', icon)
        self._attr_unique_id += '_compact'
        self.unit = unit

    @property
    def native_value(self):
        return format_value(self.coordinator.data.get(self.key), self.unit,
                            decimal_separator(self.hass))
