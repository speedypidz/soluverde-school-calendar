"""Alternating weeks and per-profile calendar overrides."""

from datetime import date, datetime
from pathlib import Path
import sys
import unittest

sys.path.append(str(Path(__file__).resolve().parents[1] / "custom_components" /
                    "soluverde_school_calendar"))
from exceptions import PARIS, decode, next_exception
from timetable import Rotation, next_boundary, parse_day, project

NOW = datetime(2027, 1, 4, 8, 30, tzinfo=PARIS)
A = (parse_day("08:00-10:00"),) + ((),) * 6
B = ((), parse_day("09:00-11:00")) + ((),) * 5


def event(title="Trip", start="11:00", end="14:00"):
    return decode({"summary": title, "all_day": False,
                   "start": f"2027-01-04T{start}:00+01:00", "end": f"2027-01-04T{end}:00+01:00"})


class RotationTests(unittest.TestCase):
    def test_year_boundary(self):
        rotation = Rotation(date(2026, 12, 31))
        self.assertEqual(rotation.label(date(2027, 1, 3)), "A")
        self.assertEqual(rotation.label(NOW.date()), "B")
        self.assertEqual(rotation.label(date(2026, 12, 21)), "B")

    def test_pause(self):
        rotation = Rotation(NOW.date(), lambda day: 11 <= day.day <= 15)
        self.assertEqual(rotation.label(date(2027, 1, 18)), "B")
        self.assertEqual(rotation.label(date(2027, 1, 25)), "A")
        self.assertEqual(rotation.label(date(2026, 12, 28)), "B")

    def test_partial_break_and_unknown(self):
        self.assertEqual(Rotation(NOW.date(), lambda d: d.day < 8).label(date(2027, 1, 11)), "B")
        self.assertIsNone(Rotation(NOW.date(), lambda d: None).label(date(2027, 1, 11)))

    def test_alternating_forecast(self):
        data = project(NOW, A, lambda _: "school_day", Rotation(NOW.date()), B)
        self.assertEqual(data["next_school_day"], date(2027, 1, 12))
        self.assertTrue(data["in_class"])

    def test_cancel_range(self):
        change = decode({"summary": "Closure", "all_day": True,
                         "start": "2027-01-04", "end": "2027-01-06"})
        data = project(NOW, A, lambda _: "school_day", events=[event(), change])
        self.assertEqual(data["absence_reason"], "cancelled")
        self.assertFalse(data["school_today"])
        self.assertEqual(data["next_school_day"], date(2027, 1, 11))

    def test_replace(self):
        data = project(NOW, A, lambda _: "public_holiday", events=[event()])
        self.assertFalse(data["in_class"])
        self.assertTrue(data["school_afternoon"])
        self.assertEqual(data["next_start"].hour, 11)

    def test_add_and_merge(self):
        extra = event("+ Trip", "09:00")
        data = project(NOW, A, lambda _: "school_day", events=[extra])
        self.assertTrue(data["in_class"])
        self.assertEqual(data["next_end"].hour, 14)
        self.assertEqual(next_boundary(NOW, A, events=[extra]).hour, 9)

    def test_extra_on_closed_day(self):
        data = project(NOW, A, lambda _: "school_holiday", events=[event("+ Trip")])
        self.assertTrue(data["school_today"])
        self.assertFalse(data["in_class"])

    def test_next_exception_matches_earliest_start(self):
        today = date(2027, 1, 3)
        later = decode({"summary": "Closure", "all_day": True,
                        "start": "2027-01-05", "end": "2027-01-06"})
        events = [later, event("Afternoon", "13:00"), event("+ Workshop", "08:00", "09:00")]
        self.assertEqual(next_exception(events, today), (NOW.date(), "Workshop"))
        self.assertEqual(next_exception(events, NOW.date()), (date(2027, 1, 5), "Closure"))

    def test_next_exception_all_day_and_expiry(self):
        closure = decode({"summary": "Strike", "all_day": True,
                          "start": "2027-01-04", "end": "2027-01-07"})
        events = [event(), closure]
        self.assertEqual(next_exception(events, date(2027, 1, 3)), (NOW.date(), "Strike"))
        self.assertEqual(next_exception(events, NOW.date()), (None, None))
        self.assertEqual(next_exception([], NOW.date()), (None, None))

    def test_invalid_event(self):
        for args in (("Trip", "12:00", "10:00"), ("+",), ("",), ("Trip", "02:30")):
            with self.assertRaises(ValueError):
                event(*args)
