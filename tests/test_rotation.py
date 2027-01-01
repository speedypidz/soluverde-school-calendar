"""Alternating weeks and per-profile calendar overrides."""

from datetime import date, datetime
from pathlib import Path
import sys
import unittest

sys.path.append(str(Path(__file__).resolve().parents[1] / "custom_components" /
                    "soluverde_school_calendar"))
from zoneinfo import ZoneInfo
from exceptions import decode, remove

PARIS = ZoneInfo("Europe/Paris")
from timetable import next_exception as upcoming
from timetable import period_for, save_period, Rotation, build_day, day_events, parse_day, project as forecast

NOW = datetime(2027, 1, 4, 8, 30, tzinfo=PARIS)
A = (parse_day("08:00-10:00"),) + ((),) * 6
B = ((), parse_day("09:00-11:00")) + ((),) * 5


def event(title="Trip", start="11:00", end="14:00"):
    return decode({"summary": title, "all_day": False,
                   "start": f"2027-01-04T{start}:00+01:00", "end": f"2027-01-04T{end}:00+01:00"})


def daily(day, week, closure=lambda _: "school_day", rotation=None, week_b=(), events=()):
    label = rotation.label(day) if rotation else "fixed"
    weekly = (week_b if label == "B" else week)[day.weekday()]
    changes = [dict(e, uid=str(i)) for i, e in enumerate(day_events(events, day))]
    return build_day(day, PARIS, weekly, changes, label=label,
                     holiday=closure(day) == "school_holiday", public=closure(day) == "public_holiday")


def next_exception(events, today):
    return upcoming(events, today, lambda day: daily(day, A, events=events))


def project(now, *args, **kwargs):
    return forecast(now, lambda day: daily(day, *args, **kwargs), True)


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
        self.assertEqual(daily(NOW.date(), A, events=[extra]).next_boundary(NOW).hour, 9)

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

    def test_archive_legacy_and_later_timetables(self):
        old = {"academy": "Paris", "monday": "08:00-12:00"}
        new = save_period(old, {"academy": "Dijon", "valid_from": "2027-09-01",
                                "valid_until": "2028-06-30", "monday": "09:00-11:00"})
        latest = save_period(new, {"academy": "Paris", "valid_from": "2028-09-01"})
        versions = [*latest["history"], latest]
        self.assertEqual(len(versions), 3)
        self.assertNotIn("history", versions[1])
        self.assertEqual(period_for(versions, date(2027, 8, 31))[0]["monday"], old["monday"])
        self.assertEqual(period_for(versions, date(2027, 9, 1))[0]["academy"], "Dijon")
        self.assertTrue(period_for(versions, date(2028, 6, 30))[1])
        self.assertFalse(period_for(versions, date(2028, 7, 1))[1])
        self.assertTrue(period_for(versions, date(2028, 9, 1))[1])

    def test_no_classes_outside_dates_and_forecast(self):
        schedule = lambda day: (A if day > NOW.date() else ((),)*7, lambda _: "school_day", None, ())
        result = forecast(NOW, lambda day: daily(day, *schedule(day)), True)
        self.assertFalse(result["school_today"])
        self.assertEqual(result["next_school_day"], date(2027, 1, 11))

    def test_suppress_and_reschedule_one_period(self):
        week = (parse_day("08:00-10:00, 13:00-16:00"),) + ((),) * 6
        row = {"original": ["08:00:00", "10:00:00"], "skip": True, "all_day": False,
               "summary": "Cancelled", "start": "2027-01-04T08:00:00+01:00",
               "end": "2027-01-04T10:00:00+01:00"}
        data = project(NOW, week, lambda _: "school_day", events=[decode(row)])
        self.assertFalse(data["school_morning"])
        self.assertTrue(data["school_afternoon"])
        row.update(skip=False, start="2027-01-04T09:00:00+01:00")
        data = project(NOW, week, lambda _: "school_day", events=[decode(row)])
        self.assertEqual(data["next_start"].hour, 9)
        self.assertFalse(data["in_class"])

    def test_invalid_event(self):
        for args in (("Trip", "12:00", "10:00"), ("+",), ("",), ("Trip", "02:30")):
            with self.assertRaises(ValueError):
                event(*args)

class RemovalTests(unittest.TestCase):
    def setUp(self):
        self.row = {"all_day": True, "summary": "Absent", "start": "2027-01-04",
                    "end": "2027-01-09"}
        self.rows = {"one": self.row}

    def change(self, **kw):
        events = [dict(decode(row), uid=uid) for uid, row in self.rows.items()]
        return remove(self.rows, events, NOW.date(), **kw)

    def test_restore_half_in_middle(self):
        kept = list(self.change(day=date(2027, 1, 6), part="morning").values())
        self.assertEqual([(e["start"], e["end"], e.get("part")) for e in kept], [
            ("2027-01-04", "2027-01-06", None),
            ("2027-01-06", "2027-01-07", "afternoon"),
            ("2027-01-07", "2027-01-09", None)])
        self.assertEqual(self.row["end"], "2027-01-09")

    def test_restore_end_of_range(self):
        result = self.change(day=date(2027, 1, 7), last_day=date(2027, 1, 8))
        self.assertEqual(result, {"one": {**self.row, "end": "2027-01-07"}})

    def test_ambiguous_and_invalid(self):
        self.rows["two"] = self.row.copy()
        with self.assertRaisesRegex(ValueError, "ambiguous_exception"):
            self.change(day=NOW.date())
        for kw in ({}, {"uid": "one", "day": NOW.date()}, {"mode": "next", "part": "morning"},
                   {"last_day": NOW.date()}, {"day": NOW.date(), "last_day": date(2026, 1, 1)}):
            with self.assertRaisesRegex(ValueError, "remove_selection"):
                self.change(**kw)
        self.assertEqual(len(self.rows), 2)

    def test_next_excludes_today(self):
        with self.assertRaisesRegex(ValueError, "unknown_event"):
            self.change(mode="next")
        self.rows["two"] = {**self.row, "start": "2027-01-12", "end": "2027-01-13"}
        self.assertEqual(self.change(mode="next"), {"one": self.row})

    def test_local_time_and_date(self):
        row = {"all_day": False, "summary": "Workshop", "start": "2027-01-03T22:00:00+00:00",
               "end": "2027-01-03T23:00:00+00:00", "time_zone": "Pacific/Noumea"}
        decoded = decode(row)
        self.assertEqual(decoded["first"], NOW.date())
        self.assertEqual(decoded["period"][0].hour, 9)
        self.assertEqual(decode(row, ZoneInfo("America/Guadeloupe"))["first"], date(2027, 1, 3))
