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
from .timetable import DAYS, Rotation, day_events, next_boundary, parse_day, project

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
        self.academy = entry.options.get("academy", entry.data["academy"])
        self.region = entry.options.get("region", default_region(self.academy))
        area = territory(self.region)
        if area not in self.source.public:
            self.source.public[area] = PublicData(hass, area)
        self.public = self.source.public[area]
        self.week = tuple(parse_day(entry.options.get(day, "")) for day in DAYS)
        self.cancel_boundary = None
        self.options = entry.options
        self.week_b = tuple(parse_day(entry.options["week_b"].get(day, "")) for day in DAYS) \
            if entry.options.get("alternating") else ()
        self.store = Store(hass, 1, DOMAIN + ".exceptions." + entry.entry_id)
        self.rows = {}
        self.events = []
        self.edit_lock = asyncio.Lock()

    def set_rows(self, rows):
        events = [decode(row) for row in rows.values()]
        self.rows, self.events = rows, events

    def rotation(self):
        if not self.week_b:
            return None
        holiday = None
        if self.options.get("pause"):
            def holiday(day):
                return lookup(self.source.index, self.academy, day)[1]
        return Rotation(date.fromisoformat(self.options["anchor"]), holiday)


    def closure(self, day):
        holiday = lookup(self.source.index, self.academy, day)[1]
        public = public_state(self.public.index, self.region, day)
        if holiday:
            return "school_holiday"
        if public:
            return "public_holiday"
        if (self.academy, day) in self.source.bridges:
            return "school_bridge"
        if holiday is None or public is None:
            return None
        return "school_day"

    def snapshot(self):
        now = dt_util.utcnow().astimezone(PARIS)
        today = now.date()
        cutoff = dt_util.utcnow() - timedelta(hours=72)
        zone, current = lookup(self.source.index, self.academy, today)
        _, tomorrow = lookup(self.source.index, self.academy, today + timedelta(days=1))
        next_day = today + timedelta(days=1)
        rotation = self.rotation()
        changes = day_events(self.events, today)
        next_date, next_reason = next_exception(self.events, today)
        return {**project(now, self.week, self.closure, rotation, self.week_b, self.events),
                "current_week": rotation.label(today) if rotation else "fixed",
                "next_week": rotation.label(today + timedelta(days=7)) if rotation else "fixed",
                "exception_today": bool(changes),
                "exception_tomorrow": bool(day_events(self.events, next_day)),
                "exception_reason": " / ".join(e["reason"] for e in changes)[:255] or None,
                "next_exception": next_date,
                "next_exception_reason": next_reason,
                "public_holiday": public_state(self.public.index, self.region, today),
                "public_holiday_tomorrow": public_state(self.public.index, self.region, next_day),
                "school_bridge": None if current is None else (self.academy, today) in self.source.bridges,
                "school_bridge_tomorrow": None if tomorrow is None else (self.academy, next_day) in self.source.bridges,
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
            if not public or profile.public is self.public:
                profile.async_set_updated_data(profile.snapshot())
                profile.schedule()
        return success

    async def _async_update_data(self):
        await self.source.refresh()
        await self.public.refresh(self.source.today())
        if self.cancel_boundary:
            self.schedule()
        return self.snapshot()

    def schedule(self):
        self.source.profiles.add(self)
        if self.cancel_boundary:
            self.cancel_boundary()
        boundary = next_boundary(dt_util.utcnow().astimezone(PARIS), self.week,
                                 self.closure, self.rotation(), self.week_b, self.events)
        self.cancel_boundary = async_track_point_in_time(self.hass, self.on_boundary, boundary)

    async def on_boundary(self, now):
        self.cancel_boundary = None
        self.async_set_updated_data(self.snapshot())
        self.schedule()

    def stop(self):
        self.source.profiles.discard(self)
        if self.cancel_boundary:
            self.cancel_boundary()
