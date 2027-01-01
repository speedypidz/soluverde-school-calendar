"""Weekly class intervals and calendar-aware projections in local school time."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
import re

DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
FLAGS = ("school_today", "school_tomorrow", "in_class", "school_morning", "school_afternoon")
SENSORS = ("next_school_day", "next_start", "next_end", "absence_reason")
REASONS = ("school_day", "school_holiday", "public_holiday", "school_bridge", "no_classes", "cancelled")


def parse_day(value):
    """Validate ordered, non-overlapping daytime periods."""
    if not value.strip():
        return ()
    periods = []
    for item in value.split(","):
        match = re.fullmatch(r"\s*([0-9]{2}:[0-9]{2})\s*-\s*([0-9]{2}:[0-9]{2})\s*", item)
        if not match:
            raise ValueError("Invalid time range")
        start, end = map(time.fromisoformat, match.groups())
        # Keep the supported school day starting at 03:00 local time.
        if start < time(3) or start >= end or (periods and start < periods[-1][1]):
            raise ValueError("Invalid or overlapping class periods")
        periods.append((start, end))
    return tuple(periods)


def monday(day):
    return day - timedelta(days=day.weekday())


class Rotation:
    """Anchor week A to a Monday, counting complete Monday-Friday breaks once."""

    def __init__(self, anchor, holiday=None):
        self.anchor = monday(anchor)
        self.holiday = holiday
        self.labels = {self.anchor: "A"}

    def label(self, day):
        target = monday(day)
        if not self.holiday:
            return "AB"[((target - self.anchor).days // 7) % 2]
        if target in self.labels:
            return self.labels[target]
        cursor = min(self.labels, key=lambda key: abs((target - key).days))
        step = timedelta(days=7 if target > cursor else -7)
        while cursor != target:
            start = min(cursor, cursor + step)
            label = self.labels[cursor]
            if label:
                days = [self.holiday(start + timedelta(days=i)) for i in range(5)]
                if False in days:
                    label = "B" if label == "A" else "A"
                elif None in days:
                    return None
            cursor += step
            self.labels[cursor] = label
        return self.labels[target]


def day_events(events, day):
    return [e for e in events if e["first"] <= day < e["until"]]


def merge_periods(periods):
    merged = []
    for start, end in sorted(periods):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged


DISPLAY = {"show_classes": True, "show_holidays": True, "show_public": True,
           "show_bridges": True, "show_exceptions": True, "show_lunch": False,
           "show_weeks": False}


def save_period(previous, values):
    """Later start dates archive the earlier version without recursive histories."""
    result = dict(values)
    history = list(previous.get("history", []))
    start = values.get("valid_from")
    if start and start > previous.get("valid_from", "") and previous.get("academy"):
        old = {k: v for k, v in previous.items() if k not in DISPLAY and k != "history"}
        end = (date.fromisoformat(start) - timedelta(days=1)).isoformat()
        old["valid_until"] = min(end, old.get("valid_until", end))
        history.append(old)
    if history:
        result["history"] = history
    return result


def period_for(versions, day):
    """Dates are inclusive. In a gap keep the local calendar but omit classes."""
    key = day.isoformat()
    for version in reversed(versions):
        if version.get("valid_from", "") <= key:
            return version, key <= version.get("valid_until", "9999-12-31")
    return versions[0], False


NOON = time(12)
VISIBILITY = {"class": "show_classes", "holiday": "show_holidays",
              "public": "show_public", "bridge": "show_bridges",
              "week": "show_weeks", "lunch": "show_lunch"}


@dataclass(frozen=True, slots=True)
class Event:
    uid: str
    kind: str
    start: datetime
    end: datetime
    title: str = ""
    all_day: bool = False

    @property
    def manual(self):
        return self.kind not in VISIBILITY

    def visible(self, options):
        key = VISIBILITY.get(self.kind, "show_exceptions")
        return options.get(key, DISPLAY[key])


@dataclass(frozen=True, slots=True)
class SchoolDay:
    events: tuple
    periods: tuple
    reason: str | None
    label: str | None
    zone: str | None
    school_known: bool
    public_known: bool

    def status(self, kind):
        if not (self.public_known if kind == "public" else self.school_known):
            return None
        return any(e.kind == kind for e in self.events)

    @property
    def exceptions(self):
        return tuple(e for e in self.events if e.manual)

    def next_boundary(self, now):
        midnight = datetime.combine(now.date() + timedelta(days=1), time.min, now.tzinfo)
        return min((t for e in self.events for t in (e.start, e.end) if now < t < midnight),
                   default=midnight)


def halves(start, end):
    if start < NOON < end:
        return ((start, NOON), (NOON, end))
    return ((start, end),)


def build_day(day, tz, weekly, changes, *, zone=None, holiday=False, public=False,
              bridge=False, public_name="", label="fixed"):
    """Build the unfiltered calendar once. Only teaching events count as attendance."""
    events = []
    midnight = datetime.combine(day, time.min, tz)
    tomorrow = midnight + timedelta(days=1)
    noon = midnight.replace(hour=12)

    def at(clock):
        return datetime.combine(day, clock, tz)

    def marker(kind, title=""):
        events.append(Event(f"info:{kind}:{day}", kind, midnight, tomorrow, title, True))

    if holiday:
        marker("holiday")
    if public:
        marker("public", public_name)
    if bridge and holiday is not None:
        marker("bridge")
    if label in ("A", "B") and day.weekday() == 0:
        marker("week", label)

    if weekly == ():
        reason = "no_classes"
    elif holiday:
        reason = "school_holiday"
    elif public:
        reason = "public_holiday"
    elif bridge:
        reason = "school_bridge"
    elif weekly is None or holiday is None or public is None:
        reason = None
    else:
        reason = "school_day"

    cancelled = set()
    replaced = set()
    removed = set()
    manual = []
    for item in changes:
        kind = item["mode"]
        part = item.get("part", "day")
        if kind == "cancel":
            cancelled.update(("morning", "afternoon") if part == "day" else (part,))
            start = noon if part == "afternoon" else datetime.combine(item["first"], time.min, tz)
            end = noon if part == "morning" else datetime.combine(item["until"], time.min, tz)
        else:
            start, end = map(at, item["period"])
            if kind == "replace":
                replaced.add("morning" if start < noon else "afternoon")
            if "original" in item:
                removed.add(item["original"])
        manual.append(Event(item["uid"], kind, start, end, item["reason"],
                            kind == "cancel" and part == "day"))

    if reason == "school_day":
        for left, right in weekly:
            for start, end in halves(left, right):
                part = "morning" if start < NOON else "afternoon"
                if part in cancelled or part in replaced or (start, end) in removed:
                    continue
                events.append(Event(f"class:{day}:{start:%H%M}-{end:%H%M}",
                                    "class", at(start), at(end)))
    for event in manual:
        part = "morning" if event.start < noon else "afternoon"
        if event.kind in ("cancel", "skip") or part not in cancelled:
            events.append(event)

    periods = tuple(merge_periods((e.start, e.end) for e in events
                                  if e.kind in ("class", "add", "edit", "replace")))
    if periods:
        reason = "school_day"
    elif len(cancelled) == 2 or reason == "school_day" or (cancelled and reason is not None):
        reason = "cancelled"
    for (_, left), (right, _) in zip(periods, periods[1:]):
        if left <= noon <= right:
            events.append(Event(f"info:lunch:{day}", "lunch", left, right))
    return SchoolDay(tuple(sorted(events, key=lambda e: (e.start, not e.all_day, e.title, e.uid))), periods, reason,
                     label, zone, holiday is not None, public is not None)


def next_exception(events, today, daily):
    for day in sorted({e["first"] for e in events if e["first"] > today}):
        for item in daily(day).exceptions:
            if item.start.date() == day:
                return day, item.title[:255]
    return None, None


def project(now, daily, configured):
    """Read attendance directly from the calendar, stopping at unknown coverage."""
    result = dict.fromkeys(FLAGS + SENSORS)
    if not configured:
        return result

    for offset in range(367):
        day = now.date() + timedelta(days=offset)
        current = daily(day)
        periods, reason = current.periods, current.reason
        if reason is None:
            if offset == 0:
                tomorrow = daily(day + timedelta(days=1))
                result["school_tomorrow"] = None if tomorrow.reason is None else bool(tomorrow.periods)
            break
        if offset == 0:
            noon = datetime.combine(day, time(12), now.tzinfo)
            result.update(
                school_today=bool(periods), absence_reason=reason,
                school_morning=any(start < noon for start, _ in periods),
                school_afternoon=any(end > noon for _, end in periods),
                in_class=any(start <= now < end for start, end in periods),
            )
        elif offset == 1:
            result["school_tomorrow"] = bool(periods)
        if offset and periods:
            result["next_school_day"] = day
        for start, end in periods:
            if start > now and result["next_start"] is None:
                result["next_start"] = start
            if end > now and result["next_end"] is None:
                result["next_end"] = end
        if result["next_school_day"] is not None:
            break
    return result
