# SoluVerde – School Calendar

English · [Français](README.fr.md)

> SoluVerde developed this integration with help from ChatGPT for design, coding, testing and documentation.

Home Assistant integration for French school calendars. The goal is to tell
automations when each student has class, including half days and exceptions.

## Development status

Preview **1.0.0-beta.3** for Home Assistant Core **2026.12.4** or later.
This preview covers metropolitan zones A, B and C only. It reports official
holiday dates, excluding bridges, from midnight in Paris up to but excluding
the return date. Alternating weeks and individual exceptions are not yet supported.
Source data comes from the [French Ministry of Education](https://www.data.gouv.fr/dataservices/api-calendrier-scolaire).

## Weekly timetable and upgrades

Replace the integration folder, restart HA and keep existing profiles. Each
profile has 23 entities. Open **Settings → Devices & services → SoluVerde – School Calendar → Configure**.
Choose days with the same timetable and enter one or two start and end times.
Leave the first form blank and submit to go straight to the weekly view.
Only the second form saves changes. Copy the examples there or enter more
than two periods per day. Enter Paris times in order, for example `08:30-11:30, 13:30-16:30` on Monday
and `09:00-12:00` on Wednesday. Leave days without classes blank. Use
non-overlapping periods between 03:00 and 23:59. Clear all days to disable the
nine timetable entities. Existing profiles start with no timetable.

- School today and tomorrow combine the weekly schedule with school holidays,
  public holidays and bridges. Use an explicit `on` condition in automations.
- Morning and afternoon refer to periods before and after noon. In class now
  is scheduled attendance, including the start and excluding the end.
- Next school day excludes today. Next class start and end are independently
  the next future boundaries, including after lunch. Predictions stop at missing
  coverage or 366 days. Unknown results are unavailable.
- The reason for no classes prioritizes unscheduled days, then school holidays,
  public holidays and bridges. It shows School day on days with classes.

## Calendar sources

Four binary sensors report public holidays
and official school bridges separately for today and tomorrow. A bridge with
identical start and end timestamps covers one day. Longer intervals exclude
the end date and may overlap public holidays. Neither changes the school
holiday sensor used by Heating Manager.

Under **Settings → Devices & services → SoluVerde – School Calendar → Configure**
choose the holiday region. Strasbourg defaults to Alsace-Moselle with Good
Friday. Other academies default to standard metropolitan holidays. For Moselle
in Nancy-Metz, select Alsace-Moselle manually. Check local Good Friday coverage.

The [government public holiday API](https://calendrier.api.gouv.fr/jours-feries/)
has a separate daily cache per region. Without a cached response, a public
holiday outage leaves the holiday values and their sync time unavailable.

## Diagnostics

Each source has a last successful sync time, a warning after 72 hours without
success (or immediately if never synced) and a refresh button. A button skips
the daily wait for that source only. All profiles sharing it update together.
A failed attempt keeps the previous timestamp and cached data.

The existing stale entity now covers school data only. If you used an earlier
beta 2 build, combine both warnings with **OR** to keep monitoring both feeds.

## Manual installation

1. Copy `custom_components/soluverde_school_calendar` to the same path under
   your HA configuration directory. Restart Home Assistant.
2. Open **Settings → Devices & services → Add integration → SoluVerde – School Calendar**.
3. Enter a unique profile name and choose an academy. Repeat for another profile.
4. Check the academy, zone, six binary calendar indicators and the four diagnostics and two buttons.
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
