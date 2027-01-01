"""Select an academy from the validated ministry data."""

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.selector import DateSelector, SelectSelector, SelectSelectorConfig
from homeassistant.helpers.update_coordinator import UpdateFailed

from .const import DOMAIN
from .timetable import DAYS, DISPLAY, parse_day, save_period
from .coordinator import shared
from .territories import AREAS
from .holidays import DEPARTMENTS, local_fields, location_options, profile_location


EXAMPLES = (
    "08:25-11:35, 13:25-16:35",
    "08:25-11:35",
    "13:25-16:35",
    "08:25-16:35",
)


def profile_fields(names, values):
    fields = {vol.Required("academy"): vol.In(names)}
    fields.update(day_fields(values))
    fields[vol.Required("alternating", default=values.get("alternating", False))] = bool
    fields[vol.Optional("valid_from")] = DateSelector()
    fields[vol.Optional("valid_until")] = DateSelector()
    for key, default in DISPLAY.items():
        fields[vol.Required(key, default=values.get(key, default))] = bool
    return fields


def day_fields(values):
    fields = {}
    choices = list(EXAMPLES)
    for day in DAYS:
        value = values.get(day, "").strip()
        if value and value not in choices:
            try:
                parse_day(value)
            except ValueError:
                continue
            choices.append(value)
    for day in DAYS:
        fields[vol.Optional(day)] = SelectSelector(
            SelectSelectorConfig(options=choices, custom_value=True, sort=False)
        )
    return fields


class LocalHolidaySteps:
    """Retain the validated profile until all local questions are answered."""

    async def _profile(self, values, errors, previous=None):
        self._pending = {"academy": values["academy"]}
        self._previous = previous or {}
        self._week = self._validate_days(values, errors)
        start, end = values.get("valid_from"), values.get("valid_until")
        history = self._previous.get("history", [])
        if start and end and end < start:
            errors["valid_until"] = "invalid_dates"
        if history and (not start or start <= history[-1]["valid_until"]):
            errors["valid_from"] = "overlap"
        if start == "0001-01-01":
            errors["valid_from"] = "invalid_dates"
        for key in ("valid_from", "valid_until", *DISPLAY):
            if key in values:
                self._week[key] = values[key]
        if errors:
            return None
        if values.get("alternating"):
            return await self.async_step_week_b()
        return await self._local_steps()

    @staticmethod
    def _validate_days(values, errors):
        week = {}
        for day in DAYS:
            value = values.get(day, "").strip()
            try:
                if parse_day(value):
                    week[day] = value
            except ValueError:
                errors[day] = "invalid_period"
        return week

    async def async_step_week_b(self, user_input=None):
        values = self._previous.get("week_b", self._week) if user_input is None else user_input
        errors = {}
        if user_input is not None:
            week_b = self._validate_days(values, errors)
            if not errors:
                self._week.update(alternating=True, week_b=week_b, anchor=values["anchor"],
                                  pause=values.get("pause", False))
                return await self._local_steps()
        fields = {
            vol.Required("anchor"): DateSelector(),
            vol.Required("pause", default=values.get("pause", self._previous.get("pause", False))): bool,
            **day_fields(values),
        }
        suggested = dict(values)
        if user_input is None and "anchor" in self._previous:
            suggested["anchor"] = self._previous["anchor"]
        return self.async_show_form(
            step_id="week_b", errors=errors,
            data_schema=self.add_suggested_values_to_schema(vol.Schema(fields), suggested),
        )

    async def _local_steps(self):
        values = self._pending
        nancy, local = local_fields(values["academy"])
        if nancy:
            return await self.async_step_department()
        if local:
            return await self.async_step_good_friday()
        return self._finish()

    async def async_step_department(self, user_input=None):
        if user_input is None:
            schema = vol.Schema({vol.Required("department"): vol.In(DEPARTMENTS)})
            return self.async_show_form(
                step_id="department",
                data_schema=self.add_suggested_values_to_schema(schema, self._previous),
            )
        self._pending["department"] = user_input["department"]
        if local_fields(**self._pending)[1]:
            return await self.async_step_good_friday()
        return self._finish()

    async def async_step_good_friday(self, user_input=None):
        if user_input is None or user_input.get("good_friday") not in ("open", "closed"):
            selector = SelectSelector(SelectSelectorConfig(
                options=["closed", "open"], mode="list", translation_key="good_friday",
            ))
            schema = vol.Schema({vol.Required("good_friday"): selector})
            if ("good_friday" in self._previous
                    and self._pending["academy"] == self._previous["academy"]):
                choice = "closed" if self._previous["good_friday"] else "open"
                schema = self.add_suggested_values_to_schema(schema, {"good_friday": choice})
            return self.async_show_form(step_id="good_friday", data_schema=schema)
        self._pending["good_friday"] = user_input["good_friday"] == "closed"
        return self._finish()

    def _finish(self):
        options = location_options(self._pending)
        assert options is not None
        return self._save_profile({**options, **self._week})


class TimetableOptions(LocalHolidaySteps, config_entries.OptionsFlowWithReload):
    """Edit a whole profile without replacing its entry or entity IDs."""

    def _save_profile(self, options):
        previous = {**self.config_entry.data, **self.config_entry.options}
        return self.async_create_entry(title="", data=save_period(previous, options))

    async def async_step_init(self, user_input=None):
        entry = self.config_entry
        source = shared(self.hass)
        previous = profile_location(entry.data, entry.options)
        names = sorted(set(source.choices(source.index)) | set(AREAS) | {previous["academy"]})
        values = {**entry.options, **previous} if user_input is None else user_input
        errors = {}
        if user_input is not None:
            result = await self._profile(values, errors, {**entry.options, **previous})
            if result is not None:
                return result
        fields = profile_fields(names, values)
        schema = self.add_suggested_values_to_schema(vol.Schema(fields), values)
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors,
                                    description_placeholders={"time_zone": self.hass.config.time_zone})


class SchoolFlow(LocalHolidaySteps, config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def _save_profile(self, options):
        return self.async_create_entry(
            title=self._name, data={"academy": options["academy"]}, options=options
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return TimetableOptions()

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            name = user_input["name"].strip()
            if not name:
                errors["name"] = "empty_name"
            elif any(e.title.casefold() == name.casefold() for e in self._async_current_entries()):
                errors["name"] = "duplicate_name"
            else:
                self._name = name
                return await self.async_step_timetable()
        return self.async_show_form(
            step_id="user", errors=errors,
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({vol.Required("name"): str}), user_input or {}
            ),
        )

    async def async_step_timetable(self, user_input=None):
        """Keep the text input for the name out of the timetable dialog."""
        source = shared(self.hass)
        try:
            await source.refresh()
        except UpdateFailed:
            return self.async_abort(reason="cannot_connect")
        names = sorted(set(source.choices(source.index)) | set(AREAS))
        if not names:
            return self.async_abort(reason="no_data")
        errors = {}
        if user_input is not None:
            if user_input["academy"] not in names:
                errors["base"] = "no_data"
            result = await self._profile(user_input, errors)
            if result is not None:
                return result
        values = user_input or {}
        fields = profile_fields(names, values)
        return self.async_show_form(
            step_id="timetable", errors=errors,
            description_placeholders={"time_zone": self.hass.config.time_zone},
            data_schema=self.add_suggested_values_to_schema(vol.Schema(fields), values),
        )
