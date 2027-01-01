"""Local, non-recurring school exceptions. All-day ends are exclusive."""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")


def decode(row):
    summary = row["summary"].strip()
    if not summary or summary == "+":
        raise ValueError("A reason is required")
    if row["all_day"]:
        first, until = date.fromisoformat(row["start"]), date.fromisoformat(row["end"])
        if first >= until:
            raise ValueError("Invalid date range")
        return {"first": first, "until": until, "mode": "cancel", "reason": summary}
    start, end = (datetime.fromisoformat(row[key]) for key in ("start", "end"))
    if start.tzinfo is None or end.tzinfo is None:
        raise ValueError("Missing timezone")
    start, end = start.astimezone(PARIS), end.astimezone(PARIS)
    if start.date() != end.date() or start >= end or start.time() < time(3):
        raise ValueError("Use a single Paris day from 03:00")
    if "original" in row:
        original = tuple(time.fromisoformat(t) for t in row["original"])
        return {"first": start.date(), "until": start.date() + timedelta(days=1),
                "period": (start.time(), end.time()), "mode": "skip" if row.get("skip") else "edit",
                "original": original, "reason": summary}
    add = summary.startswith("+")
    return {"first": start.date(), "until": start.date() + timedelta(days=1),
            "period": (start.time(), end.time()), "mode": "add" if add else "replace",
            "reason": summary[1:].strip() if add else summary}


def bounds(row):
    if row["all_day"]:
        return tuple(datetime.combine(date.fromisoformat(row[k]), time.min, PARIS)
                     for k in ("start", "end"))
    return tuple(datetime.fromisoformat(row[k]).astimezone(PARIS) for k in ("start", "end"))


def next_exception(events, today):
    """Select the date and reason together. All-day events start at midnight."""
    event = min(
        (item for item in events if item["first"] > today),
        key=lambda item: (item["first"], item.get("period", (time.min,))[0], item["reason"]),
        default=None,
    )
    if event is None:
        return None, None
    return event["first"], event["reason"][:255]
