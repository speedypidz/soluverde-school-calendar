"""Share one ministry snapshot across entries and recompute locally at midnight."""

import asyncio
from datetime import date, datetime, timedelta
import logging
from zoneinfo import ZoneInfo

from aiohttp import ClientError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_point_in_time
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import DOMAIN, URL
from .school_engine import local_date, lookup, parse
from .holidays import bridge_index, default_region, public_state, territory
from .public_data import PublicData
from .exceptions import decode, next_exception
from .timetable import DAYS, Rotation, day_events, next_boundary, parse_day, period_for, project

_LOGGER = logging.getLogger(__name__)
PARIS = ZoneInfo("Europe/Paris")


class SchoolData:
    """Keep the last validated response, including across HA restarts."""

    def __init__(self, hass):
        self.hass = hass
        self.store = Store(hass, 1, DOMAIN + ".calendar")
        self.lock = asyncio.Lock()
        self.index = {}
        self.bridges = set()
        self.public = {}
        self.profiles = set()
        self.synced = None
        self.next_try = None
        self.loaded = False

    def today(self):
        return dt_util.utcnow().astimezone(PARIS).date()

    def choices(self, index):
        today = self.today()
        return sorted({name for name, _ in index if lookup(index, name, today)[0]})

    async def refresh(self, *, force=False):
        previous = self.synced
        async with self.lock:
            if force and previous != self.synced:
                return True
            if not self.loaded:
                cached = await self.store.async_load()
                if cached:
                    try:
                        stamp = datetime.fromisoformat(cached["synced"])
                        if stamp.tzinfo is None or stamp > dt_util.utcnow():
                            raise ValueError("Invalid cache timestamp")
                        self.index = await self.hass.async_add_executor_job(
                            parse, cached["rows"], PARIS
                        )
                        self.bridges = bridge_index(cached["rows"], PARIS, local_date)
                        self.synced = stamp
                    except (KeyError, ValueError, TypeError, AttributeError):
                        self.index = {}
                        _LOGGER.warning("Ignoring invalid school calendar cache")
                self.loaded = True

            now = dt_util.utcnow()
            if not force and self.synced and now - self.synced < timedelta(days=1):
                return
            if not force and self.next_try and now < self.next_try:
                if self.index:
                    return
                raise UpdateFailed("Waiting to retry the ministry API")
            try:
                async with asyncio.timeout(20):
                    async with async_get_clientsession(self.hass).get(URL) as response:
                        response.raise_for_status()
                        rows = await response.json(content_type=None)
                index = await self.hass.async_add_executor_job(parse, rows, PARIS)
                if not self.choices(index) or not set(self.choices(self.index)) <= set(
                    self.choices(index)
                ):
                    raise ValueError("Incomplete coverage")
                today = self.today()
                if any(key not in index and value[1][-1][1] > today
                       for key, value in self.index.items()):
                    raise ValueError("Calendar coverage regressed")
                bridges = bridge_index(rows, PARIS, local_date)
                await self.store.async_save({"rows": rows, "synced": now.isoformat()})
            except (ClientError, TimeoutError, ValueError, KeyError, TypeError,
                    AttributeError, OSError) as exc:
                self.next_try = now + timedelta(minutes=5)
                if not self.index:
                    raise UpdateFailed("Cannot load school calendar") from exc
                _LOGGER.warning("Using cached school calendar after refresh error: %s", exc)
                return False
            self.bridges = bridges
            self.index, self.synced, self.next_try = index, now, None
            return True


def shared(hass):
    if DOMAIN not in hass.data:
        hass.data[DOMAIN] = SchoolData(hass)
    return hass.data[DOMAIN]


class CalendarCoordinator(DataUpdateCoordinator):
    """Refresh locally every hour at class boundaries and Paris midnight."""

    def __init__(self, hass, entry):
        super().__init__(hass, _LOGGER, name=DOMAIN, config_entry=entry,
                         update_interval=timedelta(hours=1))
        self.source = shared(hass)
        self.options = entry.options
        self.cancel_boundary = None
        self.versions = []
        self.calendars = {}
        for record in [*entry.options.get("history", []), entry.options]:
            academy = record.get("academy", entry.data["academy"])
            region = record.get("region", default_region(academy))
            area = territory(region)
            if area not in self.source.public:
                self.source.public[area] = PublicData(hass, area)
            self.calendars[area] = self.source.public[area]
            week = tuple(parse_day(record.get(day, "")) for day in DAYS)
            other = ()
            if record.get("alternating"):
                other = tuple(parse_day(record["week_b"].get(day, "")) for day in DAYS)
            self.versions.append({**record, "academy": academy, "region": region,
                                  "week": week, "other": other, "public": self.calendars[area]})
        self.rotations = {}
        self.store = Store(hass, 1, DOMAIN + ".exceptions." + entry.entry_id)
        self.rows = {}
        self.events = []
        self.edit_lock = asyncio.Lock()

    def set_rows(self, rows):
        events = [decode(row) for row in rows.values()]
        self.rows, self.events = rows, events

    def record(self, day):
        return period_for(self.versions, day)[0]

    @property
    def academy(self):
        return self.record(self.source.today())["academy"]

    @property
    def region(self):
        return self.record(self.source.today())["region"]

    @property
    def public(self):
        return self.record(self.source.today())["public"]

    @property
    def week(self):
        return self.record(self.source.today())["week"]

    def rotation(self, day=None):
        record = self.record(day or self.source.today())
        if not record["other"]:
            return None
        key = (record["academy"], record["anchor"], record.get("pause", False))
        if key not in self.rotations:
            holiday = None
            if key[2]:
                def holiday(when):
                    return lookup(self.source.index, key[0], when)[1]
            self.rotations[key] = Rotation(date.fromisoformat(key[1]), holiday)
        return self.rotations[key]

    def schedule_for(self, day):
        record, valid = period_for(self.versions, day)
        if not valid:
            return ((),) * 7, self.closure, None, ()
        return record["week"], self.closure, self.rotation(day), record["other"]

    def week_label(self, day):
        if not period_for(self.versions, day)[1]:
            return None
        cycle = self.rotation(day)
        return cycle.label(day) if cycle else "fixed"

    def official(self, day):
        record = self.record(day)
        academy = record["academy"]
        zone, holiday = lookup(self.source.index, academy, day)
        public = public_state(record["public"].index, record["region"], day)
        bridge = (academy, day) in self.source.bridges
        return zone, holiday, public, bridge

    def closure(self, day):
        _, holiday, public, bridge = self.official(day)
        if holiday:
            return "school_holiday"
        if public:
            return "public_holiday"
        if bridge:
            return "school_bridge"
        if holiday is None or public is None:
            return None
        return "school_day"

    def snapshot(self):
        now = dt_util.utcnow().astimezone(PARIS)
        today = now.date()
        cutoff = dt_util.utcnow() - timedelta(hours=72)
        self.rotations.clear()
        next_day = today + timedelta(days=1)
        zone, current, public, bridge = self.official(today)
        _, tomorrow, public_next, bridge_next = self.official(next_day)
        configured = any((any(r["week"]) or any(r["other"]))
                         and r.get("valid_until", "9999-12-31") >= today.isoformat()
                         for r in self.versions)
        changes = day_events(self.events, today)
        next_date, next_reason = next_exception(self.events, today)
        return {**project(now, ((),) * 7, self.closure, events=self.events,
                          schedule=self.schedule_for, configured=configured),
                "current_week": self.week_label(today),
                "next_week": self.week_label(today + timedelta(days=7)),
                "exception_today": bool(changes),
                "exception_tomorrow": bool(day_events(self.events, next_day)),
                "exception_reason": " / ".join(e["reason"] for e in changes)[:255] or None,
                "next_exception": next_date,
                "next_exception_reason": next_reason,
                "public_holiday": public,
                "public_holiday_tomorrow": public_next,
                "school_bridge": None if current is None else bridge,
                "school_bridge_tomorrow": None if tomorrow is None else bridge_next,
                "academy": self.academy, "zone": zone, "school_holidays": current,
                "school_holidays_tomorrow": tomorrow, "last_sync": self.source.synced,
                "public_last_sync": self.public.synced,
                "stale": self.source.synced is None or self.source.synced <= cutoff,
                "public_stale": self.public.synced is None or self.public.synced <= cutoff}

    async def async_force_refresh(self, *, public):
        """Refresh one source and propagate its snapshot to all affected profiles."""
        if public:
            success = await self.public.refresh(self.source.today(), force=True)
        else:
            success = await self.source.refresh(force=True)
        for profile in tuple(self.source.profiles):
            if not public or self.public in profile.calendars.values():
                profile.async_set_updated_data(profile.snapshot())
                profile.schedule()
        return success

    async def _async_update_data(self):
        await self.source.refresh()
        for calendar in self.calendars.values():
            await calendar.refresh(self.source.today())
        self.rotations.clear()
        if self.cancel_boundary:
            self.schedule()
        return self.snapshot()

    def schedule(self):
        self.source.profiles.add(self)
        if self.cancel_boundary:
            self.cancel_boundary()
        now = dt_util.utcnow().astimezone(PARIS)
        boundary = next_boundary(now, *self.schedule_for(now.date()), self.events)
        self.cancel_boundary = async_track_point_in_time(self.hass, self.on_boundary, boundary)

    async def on_boundary(self, now):
        self.cancel_boundary = None
        self.async_set_updated_data(self.snapshot())
        self.schedule()

    def stop(self):
        self.source.profiles.discard(self)
        if self.cancel_boundary:
            self.cancel_boundary()
