"""School calendar sensor platform."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory

from .entity import SchoolEntity
from .timetable import REASONS, SENSORS

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(SchoolSensor(entry, key) for key in (
        "academy", "zone", "last_sync", "public_last_sync", "current_week", "next_week",
        "exception_reason", "next_exception", "next_exception_reason", *SENSORS
    ))


class SchoolSensor(SchoolEntity, SensorEntity):
    def __init__(self, entry, key):
        super().__init__(entry, key)
        if key in ("last_sync", "public_last_sync"):
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
            self._attr_device_class = SensorDeviceClass.TIMESTAMP
        elif key in ("next_start", "next_end"):
            self._attr_device_class = SensorDeviceClass.TIMESTAMP
        elif key in ("next_school_day", "next_exception"):
            self._attr_device_class = SensorDeviceClass.DATE
        elif key in ("current_week", "next_week"):
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = ["fixed", "A", "B"]
        elif key == "absence_reason":
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = list(REASONS)

    @property
    def native_value(self):
        return self.value
