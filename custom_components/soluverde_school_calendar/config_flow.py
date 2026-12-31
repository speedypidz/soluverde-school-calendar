"""Select an academy from the validated ministry data."""

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.selector import SelectSelector, SelectSelectorConfig
from homeassistant.helpers.update_coordinator import UpdateFailed

from .const import DOMAIN
from .timetable import DAYS, parse_day
from .coordinator import shared
from .holidays import REGIONS, default_region


class RegionOptions(config_entries.OptionsFlowWithReload):
    """The academy alone cannot determine local holiday observance."""

    async def async_step_init(self, user_input=None):
        errors = {}
        values = self.config_entry.options if user_input is None else user_input
        region = values.get("region", default_region(self.config_entry.data["academy"]))
        if user_input is not None:
            options = {"region": region}
            for day in DAYS:
                value = user_input.get(day, "").strip()
                try:
                    if parse_day(value):
                        options[day] = value
                except ValueError:
                    errors[day] = "invalid_period"
            if not errors:
                return self.async_create_entry(title="", data=options)
        fields = {
            vol.Required("region", default=region): SelectSelector(
                SelectSelectorConfig(options=list(REGIONS), translation_key="region")
            )
        }
        for day in DAYS:
            fields[vol.Optional(day, description={"suggested_value": values.get(day, "")})] = str
        return self.async_show_form(step_id="init", data_schema=vol.Schema(fields), errors=errors)


class SchoolFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return RegionOptions()

    async def async_step_user(self, user_input=None):
        source = shared(self.hass)
        try:
            await source.refresh()
        except UpdateFailed:
            return self.async_abort(reason="cannot_connect")
        names = source.choices(source.index)
        if not names:
            return self.async_abort(reason="no_data")
        errors = {}
        if user_input is not None:
            name = user_input["name"].strip()
            if not name:
                errors["name"] = "empty_name"
            elif any(e.title.casefold() == name.casefold() for e in self._async_current_entries()):
                errors["name"] = "duplicate_name"
            elif user_input["academy"] in names:
                return self.async_create_entry(title=name, data={"academy": user_input["academy"]})
            else:
                errors["base"] = "no_data"
        return self.async_show_form(
            step_id="user", errors=errors,
            data_schema=vol.Schema({vol.Required("name"): str,
                                    vol.Required("academy"): vol.In(names)}),
        )
