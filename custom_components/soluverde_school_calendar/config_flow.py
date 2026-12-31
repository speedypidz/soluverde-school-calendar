"""Select an academy from the validated ministry data."""

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.update_coordinator import UpdateFailed

from .const import DOMAIN
from .timetable import DAYS, parse_day
from .coordinator import shared
from .holidays import DEPARTMENTS, local_fields, location_options, profile_location


def location_schema(names, values):
    fields = {vol.Required("academy"): vol.In(names)}
    nancy, local = local_fields(values.get("academy", ""), values.get("department"))
    if nancy:
        fields[vol.Optional("department")] = vol.In(DEPARTMENTS)
    if local:
        fields[vol.Required("good_friday", default=values.get("good_friday", True))] = bool
    return fields


class TimetableOptions(config_entries.OptionsFlowWithReload):
    """Edit a whole profile without replacing its entry or entity IDs."""

    async def async_step_init(self, user_input=None):
        entry = self.config_entry
        source = shared(self.hass)
        previous = profile_location(entry.data, entry.options)
        names = sorted(set(source.choices(source.index)) | {previous["academy"]})
        values = {**entry.options, **previous} if user_input is None else user_input
        errors = {}
        if user_input is not None:
            options = location_options(values)
            if (options is None and "department" not in values
                    and getattr(self, "_asked_department", False)):
                errors["department"] = "missing_department"
            for day in DAYS:
                value = values.get(day, "").strip()
                try:
                    if parse_day(value) and options is not None:
                        options[day] = value
                except ValueError:
                    errors[day] = "invalid_period"
            if options is not None and not errors:
                return self.async_create_entry(title="", data=options)
        self._asked_department = local_fields(values["academy"])[0]
        fields = location_schema(names, values)
        for day in DAYS:
            fields[vol.Optional(day)] = str
        schema = self.add_suggested_values_to_schema(vol.Schema(fields), values)
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)


class SchoolFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return TimetableOptions()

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
                options = location_options(user_input)
                if options is not None:
                    return self.async_create_entry(
                        title=name, data={"academy": user_input["academy"]}, options=options
                    )
                if ("department" not in user_input
                        and getattr(self, "_asked_department", False)):
                    errors["department"] = "missing_department"
            else:
                errors["base"] = "no_data"
        values = user_input or {}
        self._asked_department = local_fields(values.get("academy", ""))[0]
        fields = {vol.Required("name"): str, **location_schema(names, values)}
        return self.async_show_form(
            step_id="user", errors=errors,
            data_schema=self.add_suggested_values_to_schema(vol.Schema(fields), values),
        )
