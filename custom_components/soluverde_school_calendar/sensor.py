"""School calendar sensor platform."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory

from .entity import SchoolEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(SchoolSensor(entry, key) for key in (
        "academy", "zone", "last_sync", "public_last_sync"
    ))


class SchoolSensor(SchoolEntity, SensorEntity):
    def __init__(self, entry, key):
        super().__init__(entry, key)
        if key in ("last_sync", "public_last_sync"):
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
            self._attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def native_value(self):
        return self.value
