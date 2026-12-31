"""Select an academy from the validated ministry data."""

from datetime import time

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.selector import SelectSelector, SelectSelectorConfig, TimeSelector
from homeassistant.helpers.update_coordinator import UpdateFailed

from .const import DOMAIN
from .timetable import DAYS, parse_day
from .coordinator import shared
from .holidays import REGIONS, default_region


class TimetableOptions(config_entries.OptionsFlowWithReload):
    """Apply shared class times, then review the whole week before saving."""

    async def async_step_init(self, user_input=None):
        fields = {
            vol.Optional("days"): SelectSelector(SelectSelectorConfig(
                options=list(DAYS), multiple=True, translation_key="days"
            ))
        }
        pairs = (("start", "end"), ("second_start", "second_end"))
        for start, end in pairs:
            fields[vol.Optional(start)] = TimeSelector()
            fields[vol.Optional(end)] = TimeSelector()

        errors = {}
        if user_input is not None:
            days = user_input.get("days", [])
            periods = []
            for start, end in pairs:
                left, right = user_input.get(start), user_input.get(end)
                if not left and not right:
                    continue
                if not left or not right:
                    errors[end if left else start] = "missing_time"
                    continue
                begin, finish = time.fromisoformat(left), time.fromisoformat(right)
                if begin.second or finish.second or begin.microsecond or finish.microsecond:
                    errors[start if begin.second or begin.microsecond else end] = "seconds"
                    continue
                periods.append(f"{begin:%H:%M}-{finish:%H:%M}")
                try:
                    parse_day(", ".join(periods))
                except ValueError:
                    errors[start] = "invalid_period"
            if not errors:
                if days and not periods:
                    errors["start"] = "missing_time"
                elif periods and not days:
                    errors["days"] = "missing_days"
                else:
                    self._week = dict(self.config_entry.options)
                    for day in days:
                        self._week[day] = ", ".join(periods)
                    return await self.async_step_week()
        schema = self.add_suggested_values_to_schema(vol.Schema(fields), user_input or {})
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)

    async def async_step_week(self, user_input=None):
        """Keep unselected days intact and allow any number of periods."""
        errors = {}
        values = self._week if user_input is None else user_input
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
        return self.async_show_form(step_id="week", data_schema=vol.Schema(fields), errors=errors)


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
                return self.async_create_entry(title=name, data={"academy": user_input["academy"]})
            else:
                errors["base"] = "no_data"
        return self.async_show_form(
            step_id="user", errors=errors,
            data_schema=vol.Schema({vol.Required("name"): str,
                                    vol.Required("academy"): vol.In(names)}),
        )
