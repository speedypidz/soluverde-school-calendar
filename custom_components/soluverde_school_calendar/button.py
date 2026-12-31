"""On-demand refresh controls for each calendar source."""

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN
from .entity import SchoolEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(RefreshButton(entry, key) for key in (
        "refresh_school", "refresh_public"
    ))


class RefreshButton(SchoolEntity, ButtonEntity):
    """Allow a retry even when the source has never synced."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def available(self):
        return True

    @property
    def value(self):
        """Buttons use a static icon and have no calendar value."""
        return None

    async def async_press(self):
        if not await self.coordinator.async_force_refresh(
            public=self.translation_key == "refresh_public"
        ):
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="refresh_failed"
            )
