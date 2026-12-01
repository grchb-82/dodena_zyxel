from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorDeviceClass
from .entity import Base
from .const import DOMAIN
class Status(Base,BinarySensorEntity):
    _attr_device_class=BinarySensorDeviceClass.CONNECTIVITY
    @property
    def available(self): return True if self.key=='online' else super().available
    @property
    def is_on(self): return self.coordinator.last_update_success if self.key=='online' else self.coordinator.data.get(self.key)
async def async_setup_entry(hass,entry,async_add_entities):
    ap=hass.data[DOMAIN].aps[entry.entry_id]
    async_add_entities([Status(ap,k,n,i) for k,n,i in [('online','Online','lan-connect'),('cloud','Nebula connection','cloud-check'),('claim','Nebula registration','cloud-check-outline'),('ntp','NTP','clock-check')]])
