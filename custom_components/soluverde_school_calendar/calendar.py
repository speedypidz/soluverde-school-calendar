"""Editable exception calendar scoped to one school profile."""

from datetime import datetime, timedelta
from uuid import uuid4

from homeassistant.components.calendar import (
    CalendarEntity, CalendarEntityFeature, CalendarEvent, EVENT_START, EVENT_END,
)
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .entity import SchoolEntity
from .exceptions import PARIS, bounds, decode

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([ExceptionCalendar(entry, "exceptions")])


def _error(key):
    return HomeAssistantError(translation_domain=DOMAIN, translation_key=key)


def _event(uid, row):
    start, end = bounds(row)
    if row["all_day"]:
        start, end = start.date(), end.date()
    return CalendarEvent(start=start, end=end, summary=row["summary"], uid=uid,
                         description=row.get("description"), location=row.get("location"))


class ExceptionCalendar(SchoolEntity, CalendarEntity):
    _attr_supported_features = (
        CalendarEntityFeature.CREATE_EVENT | CalendarEntityFeature.UPDATE_EVENT
        | CalendarEntityFeature.DELETE_EVENT
    )

    @property
    def value(self):
        return True

    @property
    def event(self):
        now = dt_util.utcnow()
        events = [(bounds(row)[0], uid) for uid, row in self.coordinator.rows.items()
                  if bounds(row)[1] > now]
        if not events:
            return None
        _, uid = min(events)
        return _event(uid, self.coordinator.rows[uid])

    @property
    def extra_state_attributes(self):
        """Expose the current or next event ID for remove_exception."""
        event = self.event
        return {"uid": event.uid} if event else {}

    async def async_get_events(self, hass, start_date, end_date):
        events = []
        for uid, row in self.coordinator.rows.items():
            start, end = bounds(row)
            if start < end_date and end > start_date:
                events.append((start, _event(uid, row)))
        return [event for _, event in sorted(events, key=lambda pair: pair[0])]

    async def _change(self, uid, event=None, *, create=False, clear=False):
        coordinator = self.coordinator
        async with coordinator.edit_lock:
            rows = dict(coordinator.rows)
            if clear:
                rows.clear()
            elif not create and uid not in rows:
                raise _error("unknown_event")
            elif event is None:
                del rows[uid]
            else:
                if event.get("rrule") or event.get("recurrence_id"):
                    raise _error("no_repeat")
                start, end = event[EVENT_START], event[EVENT_END]
                row = {"start": start.isoformat(), "end": end.isoformat(),
                       "all_day": not isinstance(start, datetime),
                       "summary": event["summary"].strip(),
                       "description": event.get("description"), "location": event.get("location")}
                try:
                    decode(row)
                except ValueError as exc:
                    raise _error("invalid_exception") from exc
                rows[uid] = row
            await coordinator.store.async_save(rows)
            coordinator.set_rows(rows)
            coordinator.async_set_updated_data(coordinator.snapshot())
            coordinator.schedule()

    async def async_create_event(self, **kwargs):
        await self._change(uuid4().hex, kwargs, create=True)

    async def async_update_event(self, uid, event, recurrence_id=None, recurrence_range=None):
        if recurrence_id or recurrence_range:
            raise _error("no_repeat")
        await self._change(uid, event)

    async def async_delete_event(self, uid, recurrence_id=None, recurrence_range=None):
        if recurrence_id or recurrence_range:
            raise _error("no_repeat")
        await self._change(uid)

    async def async_add_exception(self, reason, day, mode="cancel", last_day=None,
                                  start=None, end=None):
        reason = reason.strip()
        if not reason or reason.startswith("+"):
            raise _error("invalid_exception")
        if mode == "cancel":
            if start or end:
                raise _error("invalid_exception")
            begin, finish = day, (last_day or day) + timedelta(days=1)
        else:
            if not start or not end or last_day:
                raise _error("invalid_exception")
            begin = datetime.combine(day, start, PARIS)
            finish = datetime.combine(day, end, PARIS)
            if mode == "add":
                reason = "+ " + reason
        await self.async_create_event(**{EVENT_START: begin, EVENT_END: finish, "summary": reason})

    async def async_remove_exception(self, uid):
        await self.async_delete_event(uid)

    async def async_clear_exceptions(self, confirm):
        if confirm is not True:
            raise _error("invalid_exception")
        await self._change(None, clear=True)
