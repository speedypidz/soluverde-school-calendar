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
from school_engine import bridge_index, lookup, parse, local_date
from holidays import location_options, profile_location
from holidays import default_region, public_index, public_state, territory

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


class CorsicaTests(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(row, location="Corse", zones="Corse") for row in sample()[:4]]
        self.rows[2].update(start_date="2027-02-12T23:00Z", end_date="2027-02-28T23:00Z")
        self.rows[3].update(start_date="2027-04-09T22:00Z", end_date="2027-04-25T22:00Z")

    def test_isolated_territories(self):
        index = parse(self.rows + sample(), PARIS)
        day = date(2027, 2, 8)
        self.assertEqual(lookup(index, "Corse", day), ("Corse", False))
        self.assertEqual(lookup(index, "Paris", day), ("Zone C", True))
        self.assertEqual(location_options({"academy": "Corse"}),
                         {"academy": "Corse", "region": "metropole"})

    def test_partial_coverage(self):
        index = parse(self.rows, PARIS)
        for day, expected in (("2027-02-13", True), ("2027-03-01", False),
                              ("2027-04-10", True), ("2027-04-26", False),
                              ("2027-07-03", True), ("2027-07-04", None),
                              ("2027-09-01", None)):
            self.assertIs(lookup(index, "Corse", date.fromisoformat(day))[1], expected)

    def test_full_export_extends_coverage(self):
        summer = dict(sample()[-1], location="Corse", zones="Corse")
        index = parse(self.rows + [summer], PARIS)
        self.assertTrue(lookup(index, "Corse", date(2027, 8, 15))[1])
        self.assertIsNone(lookup(index, "Corse", date(2027, 9, 2))[1])

    def test_incomplete_or_conflicting_export(self):
        for changes in ({"population": "Enseignants"}, {"zones": "Zone B"},
                        {"location": "Paris"}, {"end_date": "2027-04-24T22:00Z"}):
            with self.assertRaises(ValueError):
                parse(self.rows[:3] + [dict(self.rows[3], **changes)], PARIS)

    def test_ascension(self):
        row = dict(self.rows[0], description="Pont de l'Ascension",
                   start_date="2027-05-06T22:00Z", end_date="2027-05-09T22:00Z")
        self.assertEqual(bridge_index([row], PARIS),
                         {("Corse", date(2027, 5, d)) for d in (7, 8, 9)})


class RegionalTests(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(row, location="Guadeloupe", zones="Guadeloupe")
                     for row in sample()[:4]]
        self.rows[0]["end_date"] = "2026-11-02T23:00Z"
        self.rows[3].update(start_date="2027-03-24T23:00Z", end_date="2027-04-11T22:00Z")

    def test_islands_share_breaks_only(self):
        index = parse(self.rows, PARIS)
        closures = bridge_index(self.rows, PARIS)
        for name in ("Saint-Martin", "Saint-Barthélemy", "Guadeloupe"):
            self.assertEqual(lookup(index, name, date(2027, 3, 25)), ("Guadeloupe", True))
            self.assertFalse(lookup(index, name, date(2027, 4, 12))[1])
            self.assertIn((name, date(2027, 5, 7)), closures)
            self.assertEqual((name, date(2027, 3, 4)) in closures, name != "Saint-Barthélemy")
            self.assertIsNone(lookup(index, name, date(2027, 7, 4))[1])

    def test_no_inferred_coverage(self):
        index = parse(sample() + self.rows[:-1], PARIS)
        self.assertIsNone(lookup(index, "Guadeloupe", date(2027, 2, 8))[1])
        self.assertTrue(lookup(index, "Paris", date(2027, 2, 8))[1])

    def test_martinique_two_distinct_breaks(self):
        rows = [dict(row, location="Martinique", zones="Martinique") for row in self.rows]
        rows[0]["start_date"] = "2026-10-19T22:00Z"
        rows[3].update(start_date="2027-03-23T23:00Z", end_date="2027-03-31T22:00Z")
        index = parse(rows, PARIS)
        for day, expected in (("2027-03-24", True), ("2027-04-01", False),
                              ("2027-04-20", True), ("2027-05-03", False)):
            self.assertIs(lookup(index, "Martinique", date.fromisoformat(day))[1], expected)

    def test_guyane_ascension(self):
        row = dict(self.rows[0], location="Guyane", zones="Guyane",
                   description="Pont de l'Ascension", start_date="2027-04-28T22:00Z",
                   end_date="2027-05-09T22:00Z")
        closures = bridge_index([row], PARIS)
        self.assertNotIn(("Guyane", date(2027, 4, 29)), closures)
        self.assertIn(("Guyane", date(2027, 4, 30)), closures)
        self.assertNotIn(("Guyane", date(2027, 5, 10)), closures)

    def test_august_start_and_austral_summer(self):
        rows = [dict(row, location="Réunion", zones="Réunion", start_date=start, end_date=end)
                for row, (start, end) in zip(self.rows, [
                    ("2026-10-09T22:00Z", "2026-10-25T23:00Z"),
                    ("2026-12-18T23:00Z", "2027-01-31T23:00Z"),
                    ("2027-03-15T23:00Z", "2027-03-29T22:00Z"),
                    ("2027-05-04T22:00Z", "2027-05-18T22:00Z"),
                ], strict=True)]
        index = parse(rows, PARIS)
        for day, expected in (("2026-08-17", None), ("2026-08-18", False),
                              ("2027-01-31", True), ("2027-02-01", False)):
            self.assertIs(lookup(index, "La Réunion", date.fromisoformat(day))[1], expected)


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

    def test_brand_variants(self):
        for kind in ("icon", "logo"):
            for suffix, width in (("", 256), ("@2x", 512)):
                heights = []
                for theme in ("", "dark_"):
                    path = PACKAGE / "brand" / f"{theme}{kind}{suffix}.png"
                    header = path.read_bytes()[:26]
                    self.assertEqual(header[:8], b"\x89PNG\r\n\x1a\n")
                    self.assertEqual(int.from_bytes(header[16:20], "big"), width)
                    self.assertEqual(header[25], 6)  # RGBA
                    heights.append(int.from_bytes(header[20:24], "big"))
                self.assertEqual(heights[0], heights[1])
                if kind == "icon":
                    self.assertEqual(heights[0], width)

    def test_standard_academy_clears_local_choices(self):
        self.assertEqual(location_options({"academy": "Dijon", "department": "57",
                                           "good_friday": True}),
                         {"academy": "Dijon", "region": "metropole"})

    def test_nancy_metz_departments(self):
        values = {"academy": "Nancy-Metz"}
        self.assertIsNone(location_options(values))
        for code in ("54", "55", "88"):
            result = location_options({**values, "department": code, "good_friday": True})
            self.assertEqual(result["region"], "metropole")
            self.assertEqual(result["department"], code)

    def test_local_holiday_confirmation(self):
        for values in ({"academy": "Strasbourg"},
                       {"academy": "Nancy-Metz", "department": "57"}):
            self.assertIsNone(location_options(values))
            for friday, region in ((False, "alsace_moselle_no_friday"),
                                   (True, "alsace_moselle")):
                new = location_options({**values, "good_friday": friday})
                self.assertEqual(new["region"], region)
                self.assertEqual(profile_location({"academy": "Paris"}, new),
                                 {**values, "good_friday": friday})

    def test_legacy_location(self):
        data = {"academy": "Nancy-Metz"}
        self.assertEqual(profile_location(data, {"region": "metropole"}), data)
        self.assertEqual(profile_location(data, {"region": "alsace_moselle_no_friday"}),
                         {**data, "department": "57", "good_friday": False})

    def test_setup_and_options_guidance(self):
        for lang in ("en", "fr"):
            strings = json.loads((PACKAGE / "translations" / f"{lang}.json").read_text(
                encoding="utf-8"))
            setup = strings["config"]["step"]["timetable"]
            self.assertEqual(set(strings["config"]["step"]["user"]["data"]), {"name"})
            edit = strings["options"]["step"]["init"]
            self.assertEqual(setup, edit)
            for step in (setup, edit):
                self.assertTrue(step["description"].startswith("**"))
                help_text = step["data_description"]["academy"]
                for example in ("08:25-11:35, 13:25-16:35", "08:25-11:35", "08:25-16:35"):
                    self.assertTrue(any(line.endswith(" " + example)
                                        for line in help_text.splitlines()))
                for day in ("monday", "tuesday", "wednesday", "thursday",
                            "friday", "saturday", "sunday"):
                    self.assertTrue(step["data"][day][0].isupper())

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
                         {"school_holidays", "school_holidays_tomorrow", "stale", "public_stale",
                          "school_bridge", "school_bridge_tomorrow",
                          "public_holiday", "public_holiday_tomorrow",
                          "school_today", "school_tomorrow", "in_class",
                          "school_morning", "school_afternoon",
                          "exception_today", "exception_tomorrow"})

        icons = json.loads((PACKAGE / "icons.json").read_text())["entity"]
        for platform, entities in icons.items():
            self.assertEqual(set(entities), set(en["entity"][platform]))

    def test_punctual_bridge(self):
        row = dict(self.rows[0], description="Pont de l'Ascension",
                   start_date="2027-05-06T22:00Z", end_date="2027-05-06T22:00Z")
        self.assertEqual(bridge_index([row], PARIS), {("Paris", date(2027, 5, 7))})

    def test_interval_and_staff(self):
        row = dict(self.rows[0], description="Pont de l'Ascension",
                   start_date="2026-05-13T22:00Z", end_date="2026-05-17T22:00Z")
        rows = [row, dict(row, location="Other", population="Enseignants")]
        self.assertEqual(bridge_index(rows, PARIS),
                         {("Paris", date(2026, 5, d)) for d in range(14, 18)})


class HolidayTests(unittest.TestCase):
    def setUp(self):
        self.rows = {"2027-" + md: "Holiday" for md in (
            "01-01", "03-29", "05-01", "05-06", "05-08", "05-17", "07-14",
            "08-15", "11-01", "11-11", "12-25"
        )}

    def test_overseas_public_feeds(self):
        for name, area, md in (
            ("Guadeloupe", "guadeloupe", "05-27"), ("Martinique", "martinique", "05-22"),
            ("Guyane", "guyane", "06-10"), ("La Réunion", "la-reunion", "12-20"),
            ("Mayotte", "mayotte", "04-27"), ("Saint-Martin", "saint-martin", "05-28"),
            ("Saint-Barthélemy", "saint-barthelemy", "10-09"),
        ):
            self.assertEqual(territory(location_options({"academy": name})["region"]), area)
            with self.assertRaises(ValueError):
                public_index(self.rows, area, 2027)
            key = "2027-" + md
            index = public_index({**self.rows, key: "Abolition"}, area, 2027)
            self.assertTrue(public_state(index, area, date.fromisoformat(key)))

    def test_national(self):
        index = public_index(self.rows, "metropole", 2027)
        self.assertTrue(public_state(index, "metropole", date(2027, 1, 1)))
        self.assertFalse(public_state(index, "metropole", date(2027, 5, 7)))
        self.assertIsNone(public_state(index, "metropole", date(2028, 1, 1)))

    def test_local(self):
        self.rows.update({"2027-03-26": "Vendredi saint", "2027-12-26": "Saint-Étienne"})
        index = public_index(self.rows, "alsace-moselle", 2027)
        self.assertTrue(public_state(index, "alsace_moselle", date(2027, 3, 26)))
        self.assertFalse(public_state(index, "alsace_moselle_no_friday", date(2027, 3, 26)))
        self.assertTrue(public_state(index, "alsace_moselle_no_friday", date(2027, 12, 26)))

    def test_incomplete(self):
        del self.rows["2027-05-06"]
        with self.assertRaises(ValueError):
            public_index(self.rows, "metropole", 2027)

    def test_regions(self):
        self.assertEqual(default_region("Strasbourg"), "alsace_moselle")
        self.assertEqual(default_region("Nancy-Metz"), "metropole")
        self.assertEqual(territory("alsace_moselle_no_friday"), "alsace-moselle")
