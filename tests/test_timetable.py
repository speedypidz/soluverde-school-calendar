"""Regression cases for Paris class boundaries and incomplete coverage."""

from datetime import date, datetime, timedelta
from pathlib import Path
import sys
import unittest
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" /
                       "soluverde_school_calendar"))
from timetable import build_day, parse_day, project

PARIS = ZoneInfo("Europe/Paris")
MONDAY = datetime(2027, 1, 4, 8, 30, tzinfo=PARIS)
FULL = parse_day("08:30-11:30, 13:30-16:30")
WEEK = (FULL, FULL, (), FULL, FULL, (), ())


class TimetableTests(unittest.TestCase):
    def at(self, now, week=WEEK, exceptions=None):
        def daily(day):
            closure = (exceptions or {}).get(day, "school_day")
            return build_day(day, PARIS, week[day.weekday()], [],
                             holiday=None if closure is None else closure == "school_holiday",
                             public=closure == "public_holiday", bridge=closure == "school_bridge")
        return project(now, daily, any(week))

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
        self.assertEqual(build_day(MONDAY.date(), PARIS, FULL, []).next_boundary(MONDAY), data["next_end"])

    def test_lunch(self):
        now = MONDAY + timedelta(hours=3)
        data = self.at(now)
        self.assertFalse(data["in_class"])
        self.assertTrue(data["school_morning"] and data["school_afternoon"])
        self.assertEqual(build_day(now.date(), PARIS, FULL, []).next_boundary(now), MONDAY + timedelta(hours=5))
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

    def test_continuous_day_has_two_independent_events(self):
        day = MONDAY.date()
        weekly = parse_day("08:25-16:35")
        daily = lambda d: build_day(d, PARIS, weekly, [])
        morning, afternoon = daily(day).events
        self.assertNotEqual(morning.uid, afternoon.uid)
        self.assertEqual(morning.end, afternoon.start)
        self.assertEqual(morning.end.hour, 12)
        self.assertEqual(daily(day).next_boundary(MONDAY), morning.end)
        for now in (MONDAY, morning.end):
            data = project(now, daily, True)
            self.assertTrue(data["in_class"])
            self.assertEqual(data["next_end"], afternoon.end)
            self.assertEqual(data["next_start"].date(), day + timedelta(days=1))
        for part, kept in (("morning", afternoon), ("afternoon", morning)):
            change = dict(mode="cancel", part=part, first=day, until=day + timedelta(days=1),
                          uid="abc", reason="Absent")
            slot = build_day(day, PARIS, weekly, [change])
            self.assertEqual(slot.periods, ((kept.start, kept.end),))
            self.assertIn(kept, slot.events)
            self.assertEqual(slot.exceptions[0].title, "Absent")

    def test_markers_are_visible_independently_of_attendance(self):
        slot = build_day(MONDAY.date(), PARIS, FULL, [], holiday=True, public=True)
        self.assertEqual(slot.periods, ())
        self.assertTrue(slot.status("public") and slot.status("holiday"))
        self.assertFalse(any(e.visible({"show_public": False, "show_holidays": False})
                             for e in slot.events))
