"""Weekly class intervals and calendar-aware projections in local school time."""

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
        # Keep boundaries outside the Paris clock-change window.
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


def base_periods(day, week, closure, rotation, week_b, changes):
    """Weekly periods left after closures and one-off edits, before additions."""
    if any(e["mode"] == "cancel" for e in changes):
        return (), "cancelled"
    if any(e["mode"] == "replace" for e in changes):
        return (), "school_day"
    label = rotation.label(day) if rotation else "A"
    periods = (week_b if label == "B" else week)[day.weekday()]
    if label is None and periods != week_b[day.weekday()]:
        return (), None
    reason = closure(day) if periods else "no_classes"
    if reason != "school_day":
        return (), reason
    removed = {e["original"] for e in changes if "original" in e}
    remaining = tuple(p for p in periods if p not in removed)
    return remaining, "school_day" if remaining else "cancelled"


def resolve(day, tz, week, closure, rotation, week_b, events):
    changes = day_events(events, day)
    periods, reason = base_periods(day, week, closure, rotation, week_b, changes)
    if reason is None or any(e["mode"] == "cancel" for e in changes):
        return (), reason
    periods = [*periods, *(e["period"] for e in changes if e["mode"] != "skip")]
    if not periods:
        return (), reason
    return tuple((datetime.combine(day, start, tz), datetime.combine(day, end, tz))
                 for start, end in merge_periods(periods)), "school_day"


def next_boundary(now, week, closure=lambda _: "school_day", rotation=None, week_b=(), events=()):
    midnight = datetime.combine(now.date() + timedelta(days=1), time.min, now.tzinfo)
    periods, _ = resolve(now.date(), now.tzinfo, week, closure, rotation, week_b, events)
    boundaries = [t for pair in periods for t in pair]
    for event in day_events(events, now.date()):
        if event["mode"] != "cancel":
            boundaries.extend(datetime.combine(now.date(), t, now.tzinfo) for t in event["period"])
    return min((t for t in boundaries if t > now), default=midnight)


def project(now, week, closure, rotation=None, week_b=(), events=(), *, schedule=None, configured=False):
    """Never project a next event across a gap in calendar coverage."""
    result = dict.fromkeys(FLAGS + SENSORS)
    if not configured and not any(week) and not any(week_b) and not any(e["until"] > now.date() for e in events):
        return result

    def daily(day):
        if schedule is not None:
            return resolve(day, now.tzinfo, *schedule(day), events)
        return resolve(day, now.tzinfo, week, closure, rotation, week_b, events)

    for offset in range(367):
        day = now.date() + timedelta(days=offset)
        periods, reason = daily(day)
        if reason is None:
            if offset == 0:
                tomorrow, status = daily(day + timedelta(days=1))
                result["school_tomorrow"] = None if status is None else bool(tomorrow)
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
