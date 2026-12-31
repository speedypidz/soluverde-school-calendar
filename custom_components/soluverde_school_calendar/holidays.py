"""Pure date rules for public holidays and official school closures."""

from datetime import date, timedelta
from unicodedata import normalize

REGIONS = ("metropole", "alsace_moselle", "alsace_moselle_no_friday")


def territory(region):
    return "metropole" if region == "metropole" else "alsace-moselle"


def default_region(academy):
    return "alsace_moselle" if academy == "Strasbourg" else "metropole"


def public_index(rows, area, year):
    """Fail closed on missing fixed dates or incomplete movable holidays."""
    if not isinstance(rows, dict):
        raise ValueError("Expected public holidays by date")
    result = {}
    for key, label in rows.items():
        day = date.fromisoformat(key)
        if not isinstance(label, str) or not label.strip():
            raise ValueError("Missing holiday name")
        result.setdefault(day.year, {})[day] = label

    valid = {}
    for y, days in result.items():
        required = {(1, 1), (5, 1), (5, 8), (7, 14), (8, 15), (11, 1), (11, 11), (12, 25)}
        local = area == "alsace-moselle"
        if local:
            required.add((12, 26))
        if not all(date(y, m, d) in days for m, d in required):
            continue
        movable = {day for day in days if (day.month, day.day) not in required}
        if not any(
            day.weekday() == 0 and day.month in (3, 4)
            and day + timedelta(days=38) in days
            and day + timedelta(days=49) in days
            and (not local or day - timedelta(days=3) in days)
            for day in movable
        ):
            continue
        valid[y] = days
    if year not in valid:
        raise ValueError("Incomplete current year")
    return valid


def public_state(index, region, day):
    days = index.get(day.year)
    if days is None:
        return None
    if (region == "alsace_moselle_no_friday" and day.month in (3, 4)
            and day.weekday() == 4 and day + timedelta(days=3) in days):
        return False
    return day in days


def bridge_index(rows, tz, local_date):
    bridges = set()
    for row in rows:
        if row.get("zones") not in ("Zone A", "Zone B", "Zone C"):
            continue
        if row.get("population") not in (None, "", "-", "Élèves", "Elèves", "Eleves"):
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
