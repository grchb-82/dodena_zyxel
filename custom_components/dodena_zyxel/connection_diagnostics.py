"""Native SSH health sensors, independent of successful AP data updates."""
from datetime import datetime

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .connection_monitor import CONNECTION_SIGNAL
from .entity import Base

AP_SPECS = (
    ('ssh_status', 'lan-connect'),
    ('ssh_interruptions', 'lan-disconnect'),
    ('ssh_reconnections', 'connection'),
    ('ssh_last_success', 'clock-check-outline'),
    ('ssh_last_error', 'alert-circle-outline'),
)
CENTRAL_KEY = 'ssh_interruptions_total'


def snapshot(ap):
    values = ap.ssh.snapshot()
    stamp = ap.monitor.last_success
    values['ssh_last_success'] = datetime.fromisoformat(stamp) if stamp else None
    return values


def total(hub):
    return sum(ap.ssh.interruptions for ap in hub.aps.values())


def subscribe(entity):
    @callback
    def refresh():
        entity.async_write_ha_state()
    entity.async_on_remove(async_dispatcher_connect(entity.hass, CONNECTION_SIGNAL, refresh))


class APConnectionSensor(Base, SensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, ap, key, icon):
        super().__init__(ap, key, None, icon)
        del self._attr_name
        self._attr_translation_key = key
        if key == 'ssh_last_success':
            self._attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def available(self):
        # Health information must remain visible during an AP outage.
        return True

    @property
    def native_value(self):
        return snapshot(self.coordinator)[self.key]

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        subscribe(self)


def ap_sensors(ap):
    return [APConnectionSensor(ap, key, icon) for key, icon in AP_SPECS]


def central_sensors(hub):
    from .sensor import NetworkSensor

    class CentralConnectionSensor(NetworkSensor):
        _attr_entity_category = EntityCategory.DIAGNOSTIC

        def __init__(self):
            super().__init__(hub, CENTRAL_KEY, None, None, 'lan-disconnect')
            del self._attr_name
            self._attr_translation_key = CENTRAL_KEY

        @property
        def native_value(self):
            return total(self.hub)

        @property
        def extra_state_attributes(self):
            return None

        async def async_added_to_hass(self):
            await super().async_added_to_hass()
            subscribe(self)

    return [CentralConnectionSensor()]
