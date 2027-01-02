"""Validate territorial coverage before answering school calendar queries."""

from collections import defaultdict
from datetime import date, datetime, timedelta
from unicodedata import normalize

if __package__:
    from .territories import CALENDARS, local_school
else:
    from territories import CALENDARS, local_school


# https://www.ac-corse.fr/calendrier-scolaire-122048
# The ministry export omits summer until the next return date is known.
CORSICA_TERMS = [
    (date(2026, 10, 17), date(2026, 11, 2)),
    (date(2026, 12, 19), date(2027, 1, 4)),
    (date(2027, 2, 13), date(2027, 3, 1)),
    (date(2027, 4, 10), date(2027, 4, 26)),
]
CORSICA_SUMMER = date(2027, 7, 3)


# Ministry timestamps use Paris midnight even for overseas academies.
# Validate the export against the published 2026–27 academic calendars.
# Each entry gives the first school day, start of the final break, and
# required intervals (MMDD, return date exclusive). See README for sources.
REGIONAL_YEAR = {
    "Guadeloupe": ("0901", "0703", ("1017-1103", "1219-0104", "0206-0222", "0325-0412")),
    "Martinique": ("0901", "0703", ("1020-1103", "1219-0104", "0206-0222", "0324-0401")),
    "Guyane": ("0901", "0703", ("1017-1103", "1219-0104", "0206-0218", "0325-0412")),
    "Mayotte": ("0824", "0710", ("1010-1026", "1212-0111", "0220-0308", "0430-0518")),
    "Réunion": ("0818", "0703", ("1010-1026", "1219-0201", "0316-0330", "0505-0519")),
}
ISLANDS = ("Guadeloupe", "Saint-Martin", "Saint-Barthélemy")
REGIONAL_SOURCE = {name: name for name in REGIONAL_YEAR if name != "Réunion"}
REGIONAL_SOURCE.update({"La Réunion": "Réunion", **dict.fromkeys(ISLANDS, "Guadeloupe")})


def regional_date(mmdd):
    month = int(mmdd[:2])
    return date(2026 if month >= 8 else 2027, month, int(mmdd[2:]))


def regional_index(groups, index):
    for name, source in REGIONAL_SOURCE.items():
        _, summer, expected = REGIONAL_YEAR[source]
        spans = groups.get((source, 2026, source), set()).copy()
        required = {tuple(map(regional_date, pair.split("-"))) for pair in expected}
        if source == "Martinique":
            # The academy publishes two separate Easter breaks. Only the
            # first is currently present in the national JSON export.
            extra = (date(2027, 4, 20), date(2027, 5, 3))
            spans.add(extra)
            required.add(extra)
        if not required <= spans:
            continue
        start = regional_date(summer)
        remaining = spans - required
        if not remaining:
            until = start + timedelta(days=1)
            spans.add((start, until))
        elif len(remaining) == 1:
            departure, until = remaining.pop()
            if departure != start or until.year != 2027 or until.month not in (8, 9):
                continue
        else:
            continue
        index[name, 2026] = (source, sorted(spans), until)


def pupil_zone(row):
    """Use the same territory and population filters for breaks and bridges."""
    if row.get("population") not in (None, "", "-", "Élèves", "Elèves", "Eleves"):
        return None
    zone = row.get("zones")
    location = (row.get("location") or "").strip()
    if location in CALENDARS:
        return None
    if zone in REGIONAL_YEAR or location in REGIONAL_YEAR:
        return zone if location == zone and zone in REGIONAL_YEAR else None
    if location == "Corse":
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
    regional_index(groups, index)
    for (academy, year, zone), periods in groups.items():
        if zone in REGIONAL_YEAR:
            continue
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
    if academy in CALENDARS:
        return local_school(academy, day)
    if academy in REGIONAL_SOURCE:
        current = index.get((academy, 2026))
        if current:
            zone, spans, until = current
            if regional_date(REGIONAL_YEAR[zone][0]) <= day < until:
                return zone, any(start <= day < end for start, end in spans)
        return None, None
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
    # Local school closures are distinct from public holidays. The
    # Guadeloupe academy excludes Saint-Barthélemy from mid-Lent.
    bridges = set()
    if any(row.get("zones") == "Guadeloupe" and row.get("annee_scolaire") == "2026-2027"
           for row in rows):
        bridges.update((name, date(2027, 3, 4)) for name in ("Guadeloupe", "Saint-Martin"))
        bridges.update((name, date(2027, 5, 7)) for name in ISLANDS)
    for row in rows:
        if not pupil_zone(row):
            continue
        if not row["description"].casefold().strip().startswith("pont "):
            continue
        start = local_date(row["start_date"], tz)
        end = local_date(row["end_date"], tz)
        # The Guyane rectorate corrects the ministry start by one day.
        if row["zones"] == "Guyane" and start == date(2027, 4, 29):
            start = date(2027, 4, 30)
        span = (end - start).days
        if not 0 <= span <= 14:
            raise ValueError("Invalid school bridge interval")
        academy = normalize("NFC", row["location"].strip())
        # Multi-day records end at resumption. A zero-length record marks a day.
        for offset in range(max(1, span)):
            for name in ISLANDS if academy == "Guadeloupe" else (academy,):
                bridges.add((name, start + timedelta(days=offset)))
    return bridges
