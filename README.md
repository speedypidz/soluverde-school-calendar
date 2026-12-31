# SoluVerde – School Calendar

English · [Français](README.fr.md)

Home Assistant integration for French school calendars. The goal is to tell
automations when each student has class, including half days and exceptions.

## Development status

Target version **1.0.0-beta.1** for Home Assistant Core **2026.12.4** or later.
This preview covers metropolitan zones A, B and C only. It reports official
holiday dates, excluding bridges, from midnight in Paris up to but excluding
the return date. Class hours and individual timetables are not implemented yet.
Source data comes from the [French Ministry of Education](https://www.data.gouv.fr/dataservices/api-calendrier-scolaire).

## Manual installation

1. Copy `custom_components/soluverde_school_calendar` to the same path under
   your HA configuration directory. Restart Home Assistant.
2. Open **Settings → Devices & services → Add integration → SoluVerde – School Calendar**.
3. Enter a unique profile name and choose an academy. Repeat for another profile.
4. Check the academy, zone, both holiday indicators and the two diagnostics.
   Keep production automations disconnected while testing.

The first setup requires internet access. Profiles share one daily export
cached in HA storage. No profile names are sent. Stale data is flagged after
72 hours. Missing coverage yields unavailable, including September without
the preceding summer. To remove a profile, delete its entry and restart.

Run `python -m unittest discover -s tests -v` with Python 3.13+ and IANA
time zone data. The separate smoke test requires HA and internet access.

## Contributing

Use English for code, comments, commits and internal state values.
Keep the native Home Assistant translation files `translations/en.json`
and `translations/fr.json` in sync. Use fictional student profiles in tests.
