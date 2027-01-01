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
from .exceptions import PARIS, bounds, decode
from .timetable import DISPLAY, base_periods, day_events, resolve

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([SchoolCalendar(entry, "exceptions")])


def _error(key):
    return HomeAssistantError(translation_domain=DOMAIN, translation_key=key)


def _event(uid, row):
    start, end = bounds(row)
    if row["all_day"]:
        start, end = start.date(), end.date()
    return CalendarEvent(start=start, end=end, summary=row["summary"], uid=uid,
                         description=row.get("description"), location=row.get("location"))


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

    def _show(self, key):
        return self.coordinator.options.get(key, DISPLAY[key])

    def _generated(self, day):
        c = self.coordinator
        _, holiday, public, bridge = c.official(day)
        tomorrow = day + timedelta(days=1)

        def marker(kind, summary):
            return CalendarEvent(start=day, end=tomorrow, summary=summary,
                                 uid=f"info:{kind}:{day}")

        if holiday and self._show("show_holidays"):
            yield marker("holiday", self._label("holiday"))
        if bridge and self._show("show_bridges"):
            yield marker("bridge", self._label("bridge"))
        if public and self._show("show_public"):
            name = c.record(day)["public"].index[day.year][day]
            yield marker("public", name or self._label("public"))
        if self._show("show_weeks") and day.weekday() == 0:
            label = c.week_label(day)
            if label in ("A", "B"):
                yield marker("week", f"{self._label('week')} {label}")
        if not self._show("show_classes") and not self._show("show_lunch"):
            return
        schedule = c.schedule_for(day)
        if self._show("show_classes"):
            periods, _ = base_periods(day, *schedule, day_events(c.events, day))
            for start, end in periods:
                yield CalendarEvent(
                    start=datetime.combine(day, start, PARIS),
                    end=datetime.combine(day, end, PARIS),
                    summary=self._label("class"),
                    uid=f"class:{day}:{start:%H%M}-{end:%H%M}",
                )
        if self._show("show_lunch"):
            periods, _ = resolve(day, PARIS, *schedule, c.events)
            noon = datetime.combine(day, time(12), PARIS)
            for (_, left), (right, _) in zip(periods, periods[1:]):
                if left <= noon <= right:
                    yield CalendarEvent(start=left, end=right, summary=self._label("lunch"),
                                        uid=f"info:lunch:{day}")

    def _manual(self, start, end):
        if not self._show("show_exceptions"):
            return
        for uid, row in self.coordinator.rows.items():
            first, last = bounds(row)
            if first < end and last > start:
                yield _event(uid, row)

    @staticmethod
    def _bounds(event):
        if event.all_day:
            return (datetime.combine(event.start, time.min, PARIS),
                    datetime.combine(event.end, time.min, PARIS))
        return event.start, event.end

    @property
    def event(self):
        now = dt_util.utcnow().astimezone(PARIS)
        # Scan the stored exceptions once, even if a profile has no weekly lessons.
        limit = datetime.max.replace(tzinfo=PARIS) - timedelta(days=1)
        def order(item):
            first, _ = self._bounds(item)
            return (max(first, now), item.all_day, item.uid.startswith("info:"), first, item.uid)

        best = min(self._manual(now, limit), key=order, default=None)
        if not any(self._show(key) for key in DISPLAY if key != "show_exceptions"):
            return best
        for offset in range(367):
            day = now.date() + timedelta(days=offset)
            if best and self._bounds(best)[0].date() < day:
                break
            for item in self._generated(day):
                if self._bounds(item)[1] > now and (best is None or order(item) < order(best)):
                    best = item
        return best

    @property
    def extra_state_attributes(self):
        # Keep the beta 4 UID dedicated to exceptions for remove_exception.
        now = dt_util.utcnow()
        pending = [(bounds(row)[0], uid) for uid, row in self.coordinator.rows.items()
                   if bounds(row)[1] > now]
        if not pending or not self._show("show_exceptions"):
            return {}
        first, uid = min(pending)
        return {"uid": uid, "exception_summary": self.coordinator.rows[uid]["summary"],
                "exception_start": first.isoformat()}

    async def async_get_events(self, hass, start_date, end_date):
        if end_date <= start_date:
            return []
        events = list(self._manual(start_date, end_date))
        day = start_date.astimezone(PARIS).date()
        while datetime.combine(day, time.min, PARIS) < end_date:
            for event in self._generated(day):
                start, end = self._bounds(event)
                if start < end_date and end > start_date:
                    events.append(event)
            day += timedelta(days=1)
        return sorted(events, key=lambda event: (self._bounds(event)[0], event.uid))

    def _lesson(self, uid):
        try:
            day = date.fromisoformat(uid.split(":")[1])
        except (IndexError, ValueError) as exc:
            raise _error("unknown_event") from exc
        for event in self._generated(day):
            if event.uid == uid:
                return event
        raise _error("unknown_event")

    async def _change(self, uid, event=None, *, create=False, clear=False):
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
                row = {"start": start.isoformat(), "end": end.isoformat(),
                       "all_day": not isinstance(start, datetime),
                       "summary": event["summary"].strip(),
                       "description": event.get("description"), "location": event.get("location")}
                if original:
                    if row["all_day"] or start.astimezone(PARIS).date() != lesson_day:
                        raise _error("same_day")
                    row.update(original=original, skip=skip)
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
        if uid not in self.coordinator.rows:
            raise _error("unknown_event")
        await self.async_delete_event(uid)

    async def async_clear_exceptions(self, confirm):
        if confirm is not True:
            raise _error("invalid_exception")
        await self._change(None, clear=True)
