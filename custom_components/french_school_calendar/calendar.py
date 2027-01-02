"""Virtual school calendar with persistent, single-day overrides."""

from datetime import date, datetime, time, timedelta
from uuid import uuid4

from homeassistant.components.calendar import (
    CalendarEntity, CalendarEntityFeature, CalendarEvent, EVENT_START, EVENT_END,
)
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .entity import SchoolEntity
from .exceptions import decode, remove
from .timetable import NOON, halves

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([SchoolCalendar(entry, "school_calendar")])


def _error(key):
    return HomeAssistantError(translation_domain=DOMAIN, translation_key=key)


class SchoolCalendar(SchoolEntity, CalendarEntity):
    _attr_supported_features = (
        CalendarEntityFeature.CREATE_EVENT | CalendarEntityFeature.UPDATE_EVENT
        | CalendarEntityFeature.DELETE_EVENT
    )

    @property
    def value(self):
        return True

    def _label(self, key):
        french = self.hass.config.language.startswith("fr")
        return {
            "class": ("Class", "École"),
            "holiday": ("School holidays", "Vacances scolaires"),
            "bridge": ("School bridge", "Pont scolaire"),
            "public": ("Public holiday", "Jour férié"),
            "lunch": ("Lunch break", "Pause déjeuner"),
            "week": ("Week", "Semaine"),
            "skip": ("Class cancelled", "Cours annulé"),
        }[key][int(french)]

    def _render(self, item):
        row = self.coordinator.rows.get(item.uid, {})
        title = row.get("summary") or item.title or self._label(item.kind)
        if item.kind == "week":
            title = f"{self._label('week')} {item.title}"
        return CalendarEvent(
            start=item.start.date() if item.all_day else item.start,
            end=item.end.date() if item.all_day else item.end,
            summary=title, uid=item.uid, description=row.get("description"),
            location=row.get("location"),
        )

    def _visible(self, day):
        return (event for event in self.coordinator.day(day).events
                if event.visible(self.coordinator.options))

    def _next(self, now):
        today = now.date()
        for offset in range(367):
            day = today + timedelta(days=offset)
            pending = (e for e in self._visible(day) if e.end > now)
            item = min(pending, default=None, key=lambda e: (
                max(e.start, now), e.all_day, e.uid.startswith("info:"), e.start, e.uid
            ))
            if item:
                return self._render(item)
        for day in sorted({e["first"] for e in self.coordinator.events
                           if (e["first"] - today).days > 366}):
            for item in self._visible(day):
                if item.manual:
                    return self._render(item)
        return None

    _snapshot = None
    _current = None

    @property
    def event(self):
        if self._snapshot is not self.coordinator.data:
            self._current = self._next(dt_util.utcnow().astimezone(self.coordinator.tz))
            self._snapshot = self.coordinator.data
        return self._current

    @property
    def extra_state_attributes(self):
        now = dt_util.utcnow().astimezone(self.coordinator.tz)
        days = sorted({max(now.date(), e["first"]) for e in self.coordinator.events
                       if e["until"] > now.date()})
        for day in days:
            for item in self._visible(day):
                if item.manual and item.end > now:
                    return {"uid": item.uid, "exception_summary": item.title,
                            "exception_start": item.start.isoformat()}
        return {}

    async def async_get_events(self, hass, start_date, end_date):
        if end_date <= start_date:
            return []
        events = {}
        day = start_date.astimezone(self.coordinator.tz).date()
        while datetime.combine(day, time.min, self.coordinator.tz) < end_date:
            for item in self._visible(day):
                if item.start < end_date and item.end > start_date:
                    events[item.uid] = item
            day += timedelta(days=1)
        return [self._render(item) for item in events.values()]

    def _lesson(self, uid):
        try:
            day = date.fromisoformat(uid.split(":")[1])
        except (IndexError, ValueError) as exc:
            raise _error("unknown_event") from exc
        for event in self._visible(day):
            if event.uid == uid:
                return event
        raise _error("unknown_event")

    async def _change(self, uid, event=None, *, create=False, clear=False, part="day"):
        coordinator = self.coordinator
        async with coordinator.edit_lock:
            rows = dict(coordinator.rows)
            original = None
            if uid and uid.startswith("info:"):
                raise _error("read_only")
            if uid and uid.startswith("class:"):
                lesson = self._lesson(uid)
                lesson_day = lesson.start.date()
                original = [lesson.start.time().isoformat(), lesson.end.time().isoformat()]
                skip = event is None
                if skip:
                    event = {EVENT_START: lesson.start, EVENT_END: lesson.end,
                             "summary": self._label("skip")}
                uid, create = uuid4().hex, True
            elif uid in rows and "original" in rows[uid] and event is not None:
                original = rows[uid]["original"]
                lesson_day = decode(rows[uid])["first"]
                skip = False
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
                row = {"time_zone": str(coordinator.tz), "start": start.isoformat(), "end": end.isoformat(),
                       "all_day": not isinstance(start, datetime),
                       "summary": event["summary"].strip(),
                       "description": event.get("description"), "location": event.get("location")}
                if uid in rows and "part" in rows[uid] and not row["all_day"]:
                    existing = decode(rows[uid])
                    part = existing["part"]
                    first = datetime.combine(existing["first"], time.min, self.coordinator.tz)
                    noon = first.replace(hour=12)
                    expected = (first, noon) if part == "morning" else (noon, first + timedelta(days=1))
                    if (start, end) != expected:
                        raise _error("same_half")
                    row.update(start=rows[uid]["start"], end=rows[uid]["end"], all_day=True)
                if part != "day":
                    row["part"] = part
                if original:
                    if row["all_day"] or start.astimezone(self.coordinator.tz).date() != lesson_day:
                        raise _error("same_day")
                    row.update(original=original, skip=skip)
                try:
                    decoded = decode(row, coordinator.tz)
                    if "period" in decoded:
                        left, right = decoded["period"]
                        pieces = halves(left, right)
                        old = decode(rows[uid]) if uid in rows else {}
                        previous = decoded.get("original", old.get("period"))
                        if previous and (
                            len(pieces) > 1 or (left < NOON) != (previous[0] < NOON)
                        ):
                            raise _error("same_half")
                        if len(pieces) == 2:
                            split = datetime.combine(decoded["first"], NOON, self.coordinator.tz).isoformat()
                            rows[uuid4().hex] = {**row, "start": split}
                            row["end"] = split
                except ValueError as exc:
                    raise _error("invalid_exception") from exc
                rows[uid] = row
            await self._save(rows)

    async def _save(self, rows):
        coordinator = self.coordinator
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
                                  start=None, end=None, part="day"):
        reason = reason.strip()
        if not reason or reason.startswith("+"):
            raise _error("invalid_exception")
        if mode == "cancel":
            if start is not None or end is not None:
                raise _error("cancel_with_times")
            if last_day and (part != "day" or last_day < day):
                raise _error("invalid_cancel_range")
            begin, finish = day, (last_day or day) + timedelta(days=1)
        else:
            if start is None or end is None:
                raise _error("add_missing_times" if mode == "add" else "replace_missing_times")
            if last_day or part != "day":
                raise _error("cancel_fields_only")
            begin = datetime.combine(day, start, self.coordinator.tz)
            finish = datetime.combine(day, end, self.coordinator.tz)
            if mode == "add":
                reason = "+ " + reason
        await self._change(uuid4().hex, {EVENT_START: begin, EVENT_END: finish, "summary": reason},
                           create=True, part=part)

    async def async_remove_exception(self, uid=None, day=None, last_day=None, part="day", mode=None):
        coordinator = self.coordinator
        async with coordinator.edit_lock:
            try:
                rows = remove(coordinator.rows, coordinator.events, coordinator.source.today(),
                              daily=coordinator.day, uid=uid, day=day, last_day=last_day,
                              part=part, mode=mode)
            except ValueError as exc:
                raise _error(str(exc)) from exc
            await self._save(rows)

    async def async_clear_exceptions(self, confirm):
        if confirm is not True:
            raise _error("invalid_exception")
        await self._change(None, clear=True)
