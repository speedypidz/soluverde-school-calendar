"""Regression tests for the calendars supplied by territorial authorities."""

from datetime import date, timedelta
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "soluverde_school_calendar"))
from holidays import location_options, public_index, territory
from school_engine import lookup
from territories import AREAS, CALENDARS, LOCAL_BRIDGES


class TerritoryTests(unittest.TestCase):
    def test_bounds_and_returns(self):
        self.assertEqual(set(AREAS), set(CALENDARS))
        one = timedelta(days=1)
        for name, (first, until, breaks) in CALENDARS.items():
            with self.subTest(name=name):
                self.assertIsNone(lookup({}, name, first - one)[1])
                self.assertIsNone(lookup({}, name, until)[1])
                previous = first
                for start, end in breaks:
                    self.assertLessEqual(previous, start)
                    self.assertLess(start, end)
                    self.assertLessEqual(end, until)
                    self.assertTrue(lookup({}, name, start)[1])
                    self.assertTrue(lookup({}, name, end - one)[1])
                    if end < until:
                        self.assertIs(lookup({}, name, end)[1], False)
                    previous = end

    def test_saint_pierre(self):
        name = "Saint-Pierre-et-Miquelon"
        self.assertIs(lookup({}, name, date(2026, 10, 20))[1], False)
        self.assertTrue(lookup({}, name, date(2026, 10, 21))[1])
        self.assertIn((name, date(2027, 5, 7)), LOCAL_BRIDGES)
        self.assertFalse(lookup({}, name, date(2027, 5, 7))[1])

    def test_polynesia(self):
        day = date(2027, 7, 3)
        self.assertTrue(lookup({}, "Polynésie française (écoles et CJA)", day)[1])
        self.assertIs(lookup({}, "Polynésie française (collèges et lycées)", day)[1], False)

    def test_austral_return(self):
        for day, expected in ((14, True), (15, False)):
            when = date(2027, 2, day)
            self.assertIs(lookup({}, "Nouvelle-Calédonie", when)[1], expected)
            self.assertIsNone(lookup({}, "Wallis-et-Futuna", when)[1])

    def test_public_feeds(self):
        base = {f"2027-{key}": "Holiday" for key in
                "01-01 03-29 05-01 05-06 05-08 05-17 07-14 08-15 11-01 11-11 12-25".split()}
        for name, area in AREAS.items():
            with self.subTest(name=name):
                self.assertEqual(territory(location_options({"academy": name})["region"]), area)
                days = public_index(base, area, 2027)[2027]
                self.assertEqual(date(2027, 9, 24) in days, area == "nouvelle-caledonie")
                self.assertEqual(date(2027, 3, 26) in days, area == "polynesie-francaise")
                self.assertEqual(date(2027, 7, 29) in days, area == "wallis-et-futuna")
                with self.assertRaises(ValueError):
                    public_index({"2027-01-01": "Holiday"}, area, 2027)
