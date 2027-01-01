"""Validate territorial coverage before answering school calendar queries."""

from collections import defaultdict
from datetime import date, datetime, timedelta
from unicodedata import normalize


# https://www.ac-corse.fr/calendrier-scolaire-122048
# The ministry export omits summer until the next return date is known.
CORSICA_TERMS = [
    (date(2026, 10, 17), date(2026, 11, 2)),
    (date(2026, 12, 19), date(2027, 1, 4)),
    (date(2027, 2, 13), date(2027, 3, 1)),
    (date(2027, 4, 10), date(2027, 4, 26)),
]
CORSICA_SUMMER = date(2027, 7, 3)


def pupil_zone(row):
    """Use the same territory and population filters for breaks and bridges."""
    if row.get("population") not in (None, "", "-", "Élèves", "Elèves", "Eleves"):
        return None
    zone = row.get("zones")
    if (row.get("location") or "").strip() == "Corse":
        return zone if zone == "Corse" else None
    return zone if zone in ("Zone A", "Zone B", "Zone C") else None


def local_date(value, tz):
    """Convert the ministry's timestamp before taking the calendar date."""
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError("Missing UTC offset")
    return stamp.astimezone(tz).date()


def parse(rows, tz):
    """Index validated years by academy and starting year. Ignore staff dates."""
    if not isinstance(rows, list):
        raise ValueError("Expected a JSON array")
    groups = defaultdict(set)
    for row in rows:
        zone = pupil_zone(row)
        if not zone:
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
        if zone == "Corse" and year == 2026:
            if spans[:4] != CORSICA_TERMS:
                continue
            if len(spans) == 4:
                # Coverage ends after the one confirmed summer date. Never
                # interpret the coverage boundary as a return to class.
                index[academy, year] = (zone, spans, CORSICA_SUMMER + timedelta(days=1))
                continue
            if spans[4][0] != CORSICA_SUMMER:
                continue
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
        index[academy, year] = (zone, spans, spans[-1][1])
    if not index:
        raise ValueError("No complete school years")
    return index


def lookup(index, academy, day: date):
    """Return zone and holiday status. None means insufficient coverage."""
    year = day.year - (day.month < 9)
    previous = index.get((academy, year - 1))
    if previous and day < previous[2]:
        return previous[0], True
    current = index.get((academy, year))
    if not current:
        return None, None
    zone, spans, until = current
    if day >= until:
        return None, None
    if zone == "Corse" and day == CORSICA_SUMMER:
        return zone, True
    if day.month == 9 and not previous:
        return zone, None
    return zone, any(start <= day < end for start, end in spans)


def bridge_index(rows, tz):
    bridges = set()
    for row in rows:
        if not pupil_zone(row):
            continue
        if not row["description"].casefold().strip().startswith("pont "):
            continue
        start = local_date(row["start_date"], tz)
        end = local_date(row["end_date"], tz)
        span = (end - start).days
        if not 0 <= span <= 14:
            raise ValueError("Invalid school bridge interval")
        academy = normalize("NFC", row["location"].strip())
        # Multi-day records end at resumption. A zero-length record marks a day.
        for offset in range(max(1, span)):
            bridges.add((academy, start + timedelta(days=offset)))
    return bridges
