"""Pure date rules for public holidays and official school closures."""

from datetime import date, timedelta

if __package__:
    from .territories import AREAS, supplement
else:
    from territories import AREAS, supplement

# Territory-specific public holiday feed and annual abolition commemoration.
OVERSEAS = {
    "Guadeloupe": ("guadeloupe", (5, 27)),
    "Saint-Martin": ("saint-martin", (5, 28)),
    "Saint-Barthélemy": ("saint-barthelemy", (10, 9)),
    "Martinique": ("martinique", (5, 22)),
    "Guyane": ("guyane", (6, 10)),
    "Mayotte": ("mayotte", (4, 27)),
    "La Réunion": ("la-reunion", (12, 20)),
}
COMMEMORATIONS = dict(OVERSEAS.values())

DEPARTMENTS = {
    "54": "Meurthe-et-Moselle (54)", "55": "Meuse (55)",
    "57": "Moselle (57)", "88": "Vosges (88)",
}


def local_fields(academy, department=None):
    """Only request facts that cannot be inferred from the academy."""
    key = academy.casefold().replace("-", " ").split()
    nancy = key == ["nancy", "metz"]
    local = key == ["strasbourg"] or (nancy and department == "57")
    return nancy, local


def profile_location(data, options):
    """Recover old local choices without guessing a standard department."""
    academy = options.get("academy", data["academy"])
    region = options.get("region", default_region(academy))
    values = {"academy": academy}
    nancy, local = local_fields(academy, options.get("department"))
    if nancy and "department" in options:
        values["department"] = options["department"]
    elif nancy and region.startswith("alsace_moselle"):
        values["department"] = "57"
        local = True
    if local and region.startswith("alsace_moselle"):
        values["good_friday"] = region == "alsace_moselle"
    return values


def location_options(values):
    """Return None while a local choice still needs confirmation."""
    academy = values["academy"]
    department = values.get("department")
    nancy, local = local_fields(academy, department)
    result = {"academy": academy, "region": default_region(academy)}
    if nancy:
        if department not in DEPARTMENTS:
            return None
        result["department"] = department
    if local:
        if "good_friday" not in values:
            return None
        result["region"] = ("alsace_moselle" if values["good_friday"]
                            else "alsace_moselle_no_friday")
    return result


def territory(region):
    if region in COMMEMORATIONS or region in AREAS.values():
        return region
    return "metropole" if region == "metropole" else "alsace-moselle"


def default_region(academy):
    if academy in AREAS:
        return AREAS[academy]
    if academy in OVERSEAS:
        return OVERSEAS[academy][0]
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
        if area in COMMEMORATIONS:
            required.add(COMMEMORATIONS[area])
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
        supplement(area, y, days)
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
