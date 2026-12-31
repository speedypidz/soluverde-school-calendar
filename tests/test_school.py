"""Regression checks for the holiday engine and translation package."""

from datetime import date
import json
from pathlib import Path
import sys
import unittest
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "custom_components" / "soluverde_school_calendar"
sys.path.insert(0, str(PACKAGE))
from school_engine import lookup, parse

PARIS = ZoneInfo("Europe/Paris")


def sample():
    # Selected 2026-27 Paris dates from fr-en-calendrier-scolaire, in UTC.
    spans = [
        ("2026-10-16T22:00Z", "2026-11-01T23:00Z"),
        ("2026-12-18T23:00Z", "2027-01-03T23:00Z"),
        ("2027-02-05T23:00Z", "2027-02-21T23:00Z"),
        ("2027-04-02T22:00Z", "2027-04-18T22:00Z"),
        ("2027-07-02T22:00Z", "2027-09-01T22:00Z"),
    ]
    return [dict(location="Paris", zones="Zone C", population="Élèves" if i == 4 else "-",
                 description="Vacances", annee_scolaire="2026-2027",
                 start_date=start, end_date=end)
            for i, (start, end) in enumerate(spans)]


class CalendarTests(unittest.TestCase):
    def setUp(self):
        self.rows = sample()
        self.index = parse(self.rows, PARIS)

    def state(self, day):
        return lookup(self.index, "Paris", date.fromisoformat(day))[1]

    def test_dst(self):
        self.assertFalse(self.state("2026-10-16"))
        self.assertTrue(self.state("2026-10-17"))
        self.assertTrue(self.state("2026-11-01"))
        self.assertFalse(self.state("2026-11-02"))

    def test_new_year(self):
        self.assertTrue(self.state("2026-12-31"))
        self.assertTrue(self.state("2027-01-01"))
        self.assertFalse(self.state("2027-01-04"))

    def test_summer(self):
        self.assertTrue(self.state("2027-09-01"))
        self.assertIsNone(self.state("2027-09-02"))
        self.assertIsNone(self.state("2026-09-01"))

    def test_two_years(self):
        future = [dict(r, annee_scolaire="2027-2028",
                       **{k: str(int(r[k][:4])+1) + r[k][4:]
                          for k in ("start_date", "end_date")}) for r in self.rows]
        self.index = parse(self.rows + future, PARIS)
        self.assertFalse(self.state("2027-09-02"))

    def test_staff_and_bridge(self):
        staff = dict(self.rows[-1], population="Enseignants", end_date="2027-08-31T22:00Z")
        bridge = dict(self.rows[0], description="Pont de l'Ascension",
                      start_date="2027-05-06T22:00Z", end_date="2027-05-06T22:00Z")
        self.assertEqual(self.index, parse(self.rows + [staff, bridge], PARIS))
        self.assertFalse(self.state("2027-05-07"))

    def test_reject_incomplete(self):
        for rows in ([], self.rows[:-1], self.rows[1:], {}):
            with self.assertRaises(ValueError):
                parse(rows, PARIS)

    def test_offset_required(self):
        self.rows[0]["start_date"] = "2026-10-17"
        with self.assertRaises(ValueError):
            parse(self.rows, PARIS)

    def test_zones(self):
        for zone in ("Zone A", "Zone B", "Zone C"):
            index = parse([dict(r, zones=zone) for r in self.rows], PARIS)
            self.assertEqual(lookup(index, "Paris", date(2026, 12, 31)), (zone, True))
            self.assertEqual(lookup(index, "Unknown", date(2026, 12, 31)), (None, None))

    def test_translations(self):
        def keys(obj):
            if isinstance(obj, dict):
                return {k: keys(v) for k, v in obj.items()}
            self.assertTrue(obj.strip())
            return str
        en, fr = [json.loads((PACKAGE / "translations" / f"{lang}.json").read_text(
            encoding="utf-8")) for lang in ("en", "fr")]
        self.assertEqual(keys(en), keys(fr))
        self.assertEqual(set(en["entity"]["binary_sensor"]),
                         {"school_holidays", "school_holidays_tomorrow", "stale"})
