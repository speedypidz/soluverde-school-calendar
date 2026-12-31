"""Weekly class intervals and calendar-aware projections in local school time."""

from datetime import datetime, time, timedelta
import re

DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
FLAGS = ("school_today", "school_tomorrow", "in_class", "school_morning", "school_afternoon")
SENSORS = ("next_school_day", "next_start", "next_end", "absence_reason")
REASONS = ("school_day", "school_holiday", "public_holiday", "school_bridge", "no_classes")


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


def intervals(week, day, tz):
    """Resolve the schedule for a date before applying calendar closures."""
    return tuple((datetime.combine(day, start, tz), datetime.combine(day, end, tz))
                 for start, end in week[day.weekday()])


def next_boundary(now, week):
    midnight = datetime.combine(now.date() + timedelta(days=1), time.min, now.tzinfo)
    return min((t for pair in intervals(week, now.date(), now.tzinfo)
                for t in pair if t > now), default=midnight)


def project(now, week, closure):
    """Never project a next event across a gap in calendar coverage."""
    result = dict.fromkeys(FLAGS + SENSORS)
    if not any(week):
        return result
    for offset in range(367):
        day = now.date() + timedelta(days=offset)
        periods = intervals(week, day, now.tzinfo)
        reason = closure(day) if periods else "no_classes"
        if reason is None:
            # Tomorrow can still be known independently of today.
            if offset == 0:
                tomorrow = day + timedelta(days=1)
                status = closure(tomorrow) if week[tomorrow.weekday()] else "no_classes"
                result["school_tomorrow"] = None if status is None else status == "school_day"
            break
        if reason != "school_day":
            periods = ()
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
