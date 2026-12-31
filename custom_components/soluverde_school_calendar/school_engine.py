"""Interpret complete school years for mainland zones A, B and C."""

from collections import defaultdict
from datetime import date, datetime
from unicodedata import normalize


def local_date(value, tz):
    """Convert the ministry's timestamp before taking the calendar date."""
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError("Missing UTC offset")
    return stamp.astimezone(tz).date()


def parse(rows, tz):
    """Index complete years by academy and starting year. Ignore staff dates."""
    if not isinstance(rows, list):
        raise ValueError("Expected a JSON array")
    groups = defaultdict(set)
    for row in rows:
        zone = row["zones"]
        if zone not in ("Zone A", "Zone B", "Zone C"):
            continue
        if row.get("population") not in (None, "", "-", "Élèves", "Elèves", "Eleves"):
            continue
        if not row["description"].casefold().startswith("vacances"):
            continue
        location = row["location"]
        if not isinstance(location, str) or not location.strip():
            raise ValueError("Missing academy")
        start = local_date(row["start_date"], tz)
        end = local_date(row["end_date"], tz)
        year = start.year - (start.month < 9)
        if row["annee_scolaire"] != f"{year}-{year + 1}":
            continue
        groups[normalize("NFC", location.strip()), year, zone].add((start, end))

    index = {}
    for (academy, year, zone), periods in groups.items():
        spans = sorted(periods)
        # Reject truncated exports rather than reporting missing holidays as off.
        if len(spans) != 5 or spans[-1][1].month != 9:
            continue
        if not all(
            start.month in months and 7 <= (end - start).days <= 90
            for (start, end), months in zip(
                spans, ((10,), (12,), (2, 3), (3, 4, 5), (7,)), strict=True
            )
        ):
            continue
        if any(a[1] >= b[0] for a, b in zip(spans, spans[1:])):
            continue
        index[academy, year] = (zone, spans)
    if not index:
        raise ValueError("No complete school years")
    return index


def lookup(index, academy, day: date):
    """Return zone and holiday status. None means insufficient coverage."""
    year = day.year - (day.month < 9)
    previous = index.get((academy, year - 1))
    if previous and day < previous[1][-1][1]:
        return previous[0], True
    current = index.get((academy, year))
    if not current:
        return None, None
    zone, spans = current
    if day.month == 9 and not previous:
        return zone, None
    return zone, any(start <= day < end for start, end in spans)
