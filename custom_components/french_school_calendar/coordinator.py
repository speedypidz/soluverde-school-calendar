"""Share one ministry snapshot across entries and recompute locally at midnight."""

import asyncio
from datetime import date, datetime, timedelta
from functools import lru_cache
import logging
from zoneinfo import ZoneInfo

from aiohttp import ClientError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_point_in_time
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import DOMAIN, URL
from .school_engine import bridge_index, lookup, parse
from .holidays import default_region, public_state, territory
from .public_data import PublicData
from .territories import LOCAL_BRIDGES
from .exceptions import decode
from .timetable import DAYS, Rotation, build_day, day_events, next_exception, parse_day, period_for, project

_LOGGER = logging.getLogger(__name__)
# The ministry encodes civil dates at Paris midnight, including overseas records.
MINISTRY_TZ = ZoneInfo("Europe/Paris")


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

    @property
    def tz(self):
        return dt_util.get_default_time_zone()

    def today(self):
        return dt_util.utcnow().astimezone(self.tz).date()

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
                            parse, cached["rows"], MINISTRY_TZ
                        )
                        self.bridges = bridge_index(cached["rows"], MINISTRY_TZ)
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
                index = await self.hass.async_add_executor_job(parse, rows, MINISTRY_TZ)
                if not self.choices(index) or not set(self.choices(self.index)) <= set(
                    self.choices(index)
                ):
                    raise ValueError("Incomplete coverage")
                today = self.today()
                if any(value[2] > today and (key not in index or index[key][2] < value[2])
                       for key, value in self.index.items()):
                    raise ValueError("Calendar coverage regressed")
                bridges = bridge_index(rows, MINISTRY_TZ)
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
    """Refresh locally every hour at class boundaries and local midnight."""

    def __init__(self, hass, entry):
        super().__init__(hass, _LOGGER, name=DOMAIN, config_entry=entry,
                         update_interval=timedelta(hours=1))
        self.source = shared(hass)
        self.tz = self.source.tz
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
        self.store = Store(hass, 1, DOMAIN + ".calendar_overrides." + entry.entry_id)
        self.rows = {}
        self.events = []
        self._single = {}
        self._ranges = []
        self._revision = None
        self.day = lru_cache(maxsize=400)(self._build_day)
        self.edit_lock = asyncio.Lock()

    def set_rows(self, rows):
        events = [dict(decode(row), uid=uid) for uid, row in rows.items()]
        # Index single dates without expanding long absences into individual days.
        single = {}
        ranges = []
        for event in events:
            if (event["until"] - event["first"]).days == 1:
                single.setdefault(event["first"], []).append(event)
            else:
                ranges.append(event)
        self._single, self._ranges = single, ranges
        self.rows, self.events = rows, events
        self.day.cache_clear()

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

    def _build_day(self, day):
        record, valid = period_for(self.versions, day)
        academy = record["academy"]
        zone, holiday = lookup(self.source.index, academy, day)
        index = record["public"].index
        public = public_state(index, record["region"], day)
        cycle = self.rotation(day) if valid else None
        label = cycle.label(day) if cycle else ("fixed" if valid else None)
        weekly = ()
        if valid:
            weekday = day.weekday()
            weekly = record["week"][weekday]
            if label == "B":
                weekly = record["other"][weekday]
            elif label is None and weekly != record["other"][weekday]:
                weekly = None
        changes = [*self._single.get(day, ()), *day_events(self._ranges, day)]
        return build_day(
            day, self.tz, weekly, changes, zone=zone,
            holiday=holiday, public=public,
            bridge=(academy, day) in self.source.bridges or (academy, day) in LOCAL_BRIDGES,
            public_name=index[day.year][day] if public else "", label=label,
        )

    def snapshot(self):
        now = dt_util.utcnow().astimezone(self.tz)
        today = now.date()
        cutoff = now - timedelta(hours=72)
        self.tz = self.source.tz
        revision = (self.tz, self.source.synced, *(c.synced for c in self.calendars.values()))
        if revision != self._revision:
            self.rotations.clear()
            self.day.cache_clear()
            self._revision = revision
        current = self.day(today)
        tomorrow = self.day(today + timedelta(days=1))
        configured = any((any(r["week"]) or any(r["other"]))
                         and r.get("valid_until", "9999-12-31") >= today.isoformat()
                         for r in self.versions) or any(e["until"] > today for e in self.events)
        next_date, next_reason = next_exception(self.events, today, self.day)
        return {**project(now, self.day, configured),
                "current_week": current.label,
                "next_week": self.day(today + timedelta(days=7)).label,
                "exception_today": bool(current.exceptions),
                "exception_tomorrow": bool(tomorrow.exceptions),
                "exception_reason": " / ".join(dict.fromkeys(e.title for e in current.exceptions))[:255] or None,
                "next_exception": next_date,
                "next_exception_reason": next_reason,
                "public_holiday": current.status("public"),
                "public_holiday_tomorrow": tomorrow.status("public"),
                "school_bridge": current.status("bridge"),
                "school_bridge_tomorrow": tomorrow.status("bridge"),
                "academy": self.academy, "zone": current.zone,
                "school_holidays": current.status("holiday"),
                "school_holidays_tomorrow": tomorrow.status("holiday"),
                "last_sync": self.source.synced,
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
        data = self.snapshot()
        if self.cancel_boundary:
            self.schedule()
        return data

    def schedule(self):
        self.source.profiles.add(self)
        if self.cancel_boundary:
            self.cancel_boundary()
        now = dt_util.utcnow().astimezone(self.tz)
        boundary = self.day(now.date()).next_boundary(now)
        self.cancel_boundary = async_track_point_in_time(self.hass, self.on_boundary, boundary)

    async def on_boundary(self, now):
        self.cancel_boundary = None
        self.async_set_updated_data(self.snapshot())
        self.schedule()

    def stop(self):
        self.source.profiles.discard(self)
        if self.cancel_boundary:
            self.cancel_boundary()
