"""Published local calendars independent of the national export (see README)."""

from datetime import date

LOCAL_BRIDGES = {("Saint-Pierre-et-Miquelon", date(2027, 5, 7))}

AREAS = {
    "Saint-Pierre-et-Miquelon": "saint-pierre-et-miquelon",
    "Polynésie française (écoles et CJA)": "polynesie-francaise",
    "Polynésie française (collèges et lycées)": "polynesie-francaise",
    "Nouvelle-Calédonie": "nouvelle-caledonie",
    "Wallis-et-Futuna": "wallis-et-futuna",
}


def calendar(first, until, *breaks):
    """Use local civil dates, with the first day back excluded."""
    return (date.fromisoformat(first), date.fromisoformat(until),
            tuple((date.fromisoformat(a), date.fromisoformat(b)) for a, b in breaks))


def polynesia(summer):
    return calendar(
        "2026-08-11", "2027-08-24",
        ("2026-09-13", "2026-09-21"),
        ("2026-10-25", "2026-11-09"),
        ("2026-12-13", "2027-01-11"),
        ("2027-02-14", "2027-02-22"),
        ("2027-03-28", "2027-04-12"),
        ("2027-05-16", "2027-05-24"),
        (summer, "2027-08-24"),
    )


CALENDARS = {
    "Saint-Pierre-et-Miquelon": calendar(
        "2026-09-02", "2027-09-02",
        ("2026-10-21", "2026-11-02"),
        ("2026-12-19", "2027-01-04"),
        ("2027-02-20", "2027-03-08"),
        ("2027-04-17", "2027-05-03"),
        ("2027-07-02", "2027-09-02"),
    ),
    "Polynésie française (écoles et CJA)": polynesia("2027-07-03"),
    "Polynésie française (collèges et lycées)": polynesia("2027-07-04"),
    "Nouvelle-Calédonie": calendar(
        "2026-12-19", "2028-02-14",
        ("2026-12-19", "2027-02-15"),
        ("2027-04-03", "2027-04-19"),
        ("2027-06-05", "2027-06-21"),
        ("2027-08-07", "2027-08-23"),
        ("2027-10-09", "2027-10-25"),
        ("2027-12-18", "2028-02-14"),
    ),
    # No published 2027 return date. Never extrapolate from New Caledonia.
    "Wallis-et-Futuna": calendar(
        "2026-02-16", "2027-01-01",
        ("2026-04-04", "2026-04-20"),
        ("2026-06-06", "2026-06-22"),
        ("2026-08-08", "2026-08-24"),
        ("2026-10-10", "2026-10-26"),
        ("2026-12-19", "2027-01-01"),
    ),
}


def local_school(name, day):
    first, until, breaks = CALENDARS[name]
    if not first <= day < until:
        return name, None
    return name, any(a <= day < b for a, b in breaks)


def supplement(area, year, days):
    """Fill territorial omissions only after validating the API year."""
    if area == "nouvelle-caledonie":
        days.setdefault(date(year, 9, 24), "Fête de la citoyenneté")
    elif area == "wallis-et-futuna":
        for month, day, label in ((4, 28, "Saint-Pierre-Chanel"),
                                  (6, 29, "Saint-Pierre et Saint-Paul"),
                                  (7, 29, "Fête du Territoire")):
            days.setdefault(date(year, month, day), label)
    elif area == "polynesie-francaise" and year in (2026, 2027):
        days.setdefault(date(year, 3, 5), "Arrivée de l’Évangile")
        days.setdefault(date(year, 11, 20), "Matari’i")
        friday = date(2026, 4, 3) if year == 2026 else date(2027, 3, 26)
        days.setdefault(friday, "Vendredi saint")
