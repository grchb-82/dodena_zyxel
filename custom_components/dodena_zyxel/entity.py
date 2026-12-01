from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN

class Base(CoordinatorEntity):
    _attr_has_entity_name=True
    def __init__(self,ap,key,name,icon):
        super().__init__(ap); self.key=key; self._attr_unique_id=f'{ap.entry.unique_id}_{key}'; self._attr_name=name; self._attr_icon='mdi:'+icon
        self._attr_device_info={'identifiers':{(DOMAIN,ap.entry.unique_id)},'name':ap.entry.title,'manufacturer':'Zyxel','model':ap.data.get('model'),'sw_version':ap.data.get('firmware'),'serial_number':ap.entry.unique_id}
    @property
    def available(self): return super().available and self.key in self.coordinator.data

