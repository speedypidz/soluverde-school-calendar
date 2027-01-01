"""Regression cases for Paris class boundaries and incomplete coverage."""

from datetime import date, datetime, timedelta
from pathlib import Path
import sys
import unittest
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" /
                       "soluverde_school_calendar"))
from timetable import next_boundary, parse_day, project

PARIS = ZoneInfo("Europe/Paris")
MONDAY = datetime(2027, 1, 4, 8, 30, tzinfo=PARIS)
FULL = parse_day("08:30-11:30, 13:30-16:30")
WEEK = (FULL, FULL, (), FULL, FULL, (), ())


class TimetableTests(unittest.TestCase):
    def at(self, now, week=WEEK, exceptions=None):
        return project(now, week, lambda d: (exceptions or {}).get(d, "school_day"))

    def test_invalid(self):
        for value in ("08:00", "09:00-09:00", "10:00-08:00", "09:00-24:00",
                      "09:00-11:00,10:30-12:00", "08:70-11:00", "02:00-05:00"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_day(value)

    def test_unconfigured(self):
        self.assertTrue(all(v is None for v in self.at(MONDAY, ((),) * 7).values()))

    def test_start(self):
        data = self.at(MONDAY)
        self.assertTrue(data["school_today"] and data["school_tomorrow"] and data["in_class"])
        self.assertEqual(data["next_start"], MONDAY + timedelta(hours=5))
        self.assertEqual(data["next_end"], MONDAY + timedelta(hours=3))
        self.assertEqual(next_boundary(MONDAY, WEEK), data["next_end"])

    def test_lunch(self):
        now = MONDAY + timedelta(hours=3)
        data = self.at(now)
        self.assertFalse(data["in_class"])
        self.assertTrue(data["school_morning"] and data["school_afternoon"])
        self.assertEqual(next_boundary(now, WEEK), MONDAY + timedelta(hours=5))
        self.assertEqual(data["next_end"], MONDAY + timedelta(hours=8))

    def test_half_day(self):
        data = self.at(MONDAY, (parse_day("08:30-12:00"),) + WEEK[1:])
        self.assertTrue(data["school_morning"])
        self.assertFalse(data["school_afternoon"])
        self.assertEqual(data["next_school_day"], date(2027, 1, 5))

    def test_midweek(self):
        data = self.at(MONDAY + timedelta(days=1, hours=8))
        self.assertFalse(data["school_tomorrow"])
        self.assertEqual(data["next_start"], MONDAY + timedelta(days=3))
        self.assertEqual(self.at(MONDAY + timedelta(days=2))["absence_reason"], "no_classes")

    def test_closures(self):
        days = {date(2027, 1, 4): "school_holiday", date(2027, 1, 5): "public_holiday",
                date(2027, 1, 7): "school_bridge"}
        data = self.at(MONDAY, exceptions=days)
        self.assertFalse(data["school_today"])
        self.assertFalse(data["school_tomorrow"])
        self.assertEqual(data["next_start"], MONDAY + timedelta(days=4))

    def test_missing_coverage(self):
        data = self.at(MONDAY, exceptions={MONDAY.date(): None})
        self.assertIsNone(data["school_today"])
        self.assertIsNone(data["next_start"])
        self.assertTrue(data["school_tomorrow"])
        data = self.at(MONDAY, exceptions={date(2027, 1, 5): None})
        self.assertIsNone(data["next_school_day"])
        self.assertIsNone(data["school_tomorrow"])
        self.assertIsNotNone(data["next_start"])

    def test_dst(self):
        friday = datetime(2027, 3, 26, 17, tzinfo=PARIS)
        start = self.at(friday)["next_start"]
        self.assertEqual(start.isoformat(), "2027-03-29T08:30:00+02:00")
