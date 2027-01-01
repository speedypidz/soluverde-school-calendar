"""School calendar binary_sensor platform."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory

from .entity import SchoolEntity
from .timetable import FLAGS

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(SchoolBinarySensor(entry, key) for key in (
        "school_holidays", "school_holidays_tomorrow", "stale", "public_stale",
        "public_holiday", "public_holiday_tomorrow",
        "school_bridge", "school_bridge_tomorrow", "exception_today", "exception_tomorrow", *FLAGS,
    ))


class SchoolBinarySensor(SchoolEntity, BinarySensorEntity):
    def __init__(self, entry, key):
        super().__init__(entry, key)
        if key in ("stale", "public_stale"):
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
            self._attr_device_class = BinarySensorDeviceClass.PROBLEM

    @property
    def is_on(self):
        return self.value
