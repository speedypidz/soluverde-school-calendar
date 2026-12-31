"""Select an academy from the validated ministry data."""

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers.update_coordinator import UpdateFailed

from .const import DOMAIN
from .coordinator import shared


class SchoolFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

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
