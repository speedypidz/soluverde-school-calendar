"""SoluVerde school calendar entry lifecycle."""

from homeassistant.const import Platform
from homeassistant.helpers.icon import async_get_icons

from .const import DOMAIN

from .coordinator import CalendarCoordinator

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR, Platform.BUTTON]


async def async_setup_entry(hass, entry):
    coordinator = CalendarCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    # Reuse HA's cached icon translations for clients that only read state attributes.
    icons = await async_get_icons(hass, "entity", [DOMAIN])
    coordinator.entity_icons = {
        key: spec
        for platform in icons.get(DOMAIN, {}).values()
        for key, spec in platform.items()
    }
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    coordinator.schedule()
    entry.async_on_unload(coordinator.stop)
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
