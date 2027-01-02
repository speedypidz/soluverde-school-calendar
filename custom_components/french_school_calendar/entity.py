"""Common identity for each profile and its entities."""

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


class SchoolEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, entry, key):
        super().__init__(entry.runtime_data)
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)}, name=entry.title,
            entry_type=DeviceEntryType.SERVICE, manufacturer="SoluVerde",
        )

    @property
    def icon(self):
        """Expose the current icon while preserving HA registry overrides."""
        spec = self.coordinator.entity_icons.get(self._attr_translation_key, {})
        value = self.value
        state = "on" if value is True else "off" if value is False else None
        return spec.get("state", {}).get(state, spec.get("default"))

    @property
    def value(self):
        return self.coordinator.data[self._attr_translation_key]

    @property
    def available(self):
        return super().available and self.value is not None
