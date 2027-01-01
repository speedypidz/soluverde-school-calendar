"""Local, non-recurring school exceptions. All-day ends are exclusive."""

from datetime import date, datetime, time, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo


def decode(row, tz=None):
    """Recover the original local school hours, including beta 5 Paris records."""
    summary = row["summary"].strip()
    if not summary or summary == "+":
        raise ValueError("A reason is required")
    if row["all_day"]:
        first, until = date.fromisoformat(row["start"]), date.fromisoformat(row["end"])
        part = row.get("part", "day")
        if part not in ("day", "morning", "afternoon") or (
            part != "day" and (until - first).days != 1
        ) or first >= until:
            raise ValueError("Invalid date range")
        return {"first": first, "until": until, "mode": "cancel", "reason": summary, "part": part}
    start, end = (datetime.fromisoformat(row[key]) for key in ("start", "end"))
    if start.tzinfo is None or end.tzinfo is None:
        raise ValueError("Missing timezone")
    if tz is None:
        tz = ZoneInfo(row.get("time_zone", "Europe/Paris"))
    start, end = start.astimezone(tz), end.astimezone(tz)
    if start.date() != end.date() or start >= end or start.time() < time(3):
        raise ValueError("Use a single local day from 03:00")
    if "original" in row:
        original = tuple(time.fromisoformat(t) for t in row["original"])
        return {"first": start.date(), "until": start.date() + timedelta(days=1),
                "period": (start.time(), end.time()), "mode": "skip" if row.get("skip") else "edit",
                "original": original, "reason": summary}
    add = summary.startswith("+")
    return {"first": start.date(), "until": start.date() + timedelta(days=1),
            "period": (start.time(), end.time()), "mode": "add" if add else "replace",
            "reason": summary[1:].strip() if add else summary}

def remove(rows, events, today, *, daily=None, uid=None, day=None, last_day=None, part="day", mode=None):
    """Plan a single unambiguous change before saving any part of it."""
    if sum((uid is not None, day is not None, mode == "next")) != 1:
        raise ValueError("remove_selection")
    if day is None and (last_day or part != "day"):
        raise ValueError("remove_selection")
    if last_day and (last_day < day or part != "day"):
        raise ValueError("remove_selection")

    if uid is not None:
        matches = [e for e in events if e["uid"] == uid]
    elif mode == "next":
        candidates = [e for e in events if e["first"] > today]
        if daily is not None:
            for candidate_day in sorted({e["first"] for e in candidates}):
                active = {e.uid for e in daily(candidate_day).exceptions
                          if e.start.date() == candidate_day}
                if active:
                    candidates = [e for e in candidates if e["uid"] in active]
                    break
            else:
                candidates = []
        earliest = min(map(event_start, candidates), default=None)
        matches = [e for e in candidates if event_start(e) == earliest]
    else:
        last = last_day or day
        matches = [e for e in events if e["first"] <= last and day < e["until"]
                   and (part == "day" or event_part(e) in ("day", part))]
    if not matches:
        raise ValueError("unknown_event")
    if len(matches) > 1:
        raise ValueError("ambiguous_exception")

    selected = matches[0]
    result = dict(rows)
    row = result.pop(selected["uid"])
    if day is None or event_part(selected) != "day":
        return result

    # Stored ends are exclusive. Keep dates on either side and the untouched half.
    first, until = selected["first"], selected["until"]
    stop = min(last_day or day, until - timedelta(days=1)) + timedelta(days=1)
    fragments = []
    if first < day:
        fragments.append({**row, "end": day.isoformat()})
    if part != "day":
        other = "afternoon" if part == "morning" else "morning"
        fragments.append({**row, "start": day.isoformat(), "end": stop.isoformat(), "part": other})
    if stop < until:
        fragments.append({**row, "start": stop.isoformat()})
    for i, fragment in enumerate(fragments):
        result[selected["uid"] if i == 0 else uuid4().hex] = fragment
    return result


def event_part(event):
    if event["mode"] == "cancel":
        return event["part"]
    return "morning" if event["period"][0] < time(12) else "afternoon"


def event_start(event):
    if "period" in event:
        return event["first"], event["period"][0]
    return event["first"], time(12) if event_part(event) == "afternoon" else time.min
