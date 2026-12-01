"""Central manual name refresh; no AP commands or presence changes."""
from homeassistant.components.button import ButtonEntity
from .const import DOMAIN
from .network import DEVICE_INFO


async def async_setup_entry(hass, entry, async_add_entities):
    if entry.data.get('central'):
        async_add_entities([RefreshNames(hass.data[DOMAIN])])


class RefreshNames(ButtonEntity):
    _attr_has_entity_name = True
    _attr_translation_key = 'refresh_names'
    _attr_unique_id = 'network_refresh_names'
    _attr_device_info = DEVICE_INFO
    _attr_icon = 'mdi:refresh'
    _attr_should_poll = False

    def __init__(self, hub):
        self.hub = hub

    async def async_press(self):
        await self.hub.name_resolver.force_refresh(self.hass, self.hub)
