"""SoluVerde school calendar entry lifecycle."""

import voluptuous as vol
from homeassistant.const import Platform
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_platform_entity_service
from homeassistant.helpers.storage import Store
from homeassistant.helpers.icon import async_get_icons

from .const import DOMAIN

from .coordinator import CalendarCoordinator

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR, Platform.BUTTON, Platform.CALENDAR]


CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass, config):
    actions = {
        "add_exception": {
            vol.Required("reason"): cv.string,
            vol.Required("day"): cv.date,
            vol.Optional("last_day"): cv.date,
            vol.Optional("mode", default="cancel"): vol.In(["cancel", "replace", "add"]),
            vol.Optional("part", default="day"): vol.In(["day", "morning", "afternoon"]),
            vol.Optional("start"): cv.time,
            vol.Optional("end"): cv.time,
        },
        "remove_exception": {
            vol.Optional("uid"): cv.string,
            vol.Optional("day"): cv.date,
            vol.Optional("last_day"): cv.date,
            vol.Optional("part", default="day"): vol.In(["day", "morning", "afternoon"]),
            vol.Optional("mode"): vol.In(["next"]),
        },
        "clear_exceptions": {vol.Required("confirm"): vol.All(bool, vol.In([True]))},
    }
    for name, schema in actions.items():
        async_register_platform_entity_service(
            hass, DOMAIN, name, entity_domain="calendar", schema=schema, func="async_" + name
        )
    return True


async def async_remove_entry(hass, entry):
    await Store(hass, 1, DOMAIN + ".calendar_overrides." + entry.entry_id).async_remove()


async def async_setup_entry(hass, entry):
    coordinator = CalendarCoordinator(hass, entry)
    coordinator.set_rows(await coordinator.store.async_load() or {})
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
