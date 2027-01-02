# Changelog

## 1.0.0

First stable release of French School Calendar by SoluVerde.

- Set up a calendar for each student with weekly schedules, alternating weeks and dated exceptions.
- Track school days, holidays, bridges and upcoming classes in Home Assistant.
- Reuse cached data during outages. Check the coverage tables before enabling automations.
- Breaking change for beta users. Reinstall under `french_school_calendar`, recreate profiles and update action names. No automatic migration is provided.
- Wallis-et-Futuna school dates remain limited to 2026.

## 1.0.0-beta.9

- Add local school calendars for Saint-Pierre-et-Miquelon, French Polynesia and New Caledonia.
- Include Wallis-et-Futuna for 2026. Leave 2027 school dates unknown pending publication.
- Use four territory-specific public feeds and supplement missing local holidays.

## 1.0.0-beta.8

- Support the 2026–27 calendars of the five overseas departments, Saint-Martin and Saint-Barthélemy.
- Validate seven local public holiday feeds and handle local school closures independently.
- Keep existing profiles, IDs and Home Assistant wall-clock times.

## 1.0.0-beta.7

- Add Corsica to academy selection with its own school dates and national public holidays.
- Preserve existing profiles, timetable history and entity IDs.

## 1.0.0-beta.6

- Remove an exception by date, half-day, inclusive date range, next event or UID.
- Preserve unaffected dates and reject ambiguous matches without saving changes.
- Use Home Assistant local time for schedules and sensors while preserving mainland civil dates.

## 1.0.0-beta.5

- Clarify absence, extra class and schedule change labels and validation errors in English and French.
- Fresh install required. Each profile has a new school calendar identity and local override store.
- Derive attendance, upcoming classes and closure sensors from the same cached calendar events.
- Split classes and timed overrides at Paris noon while preserving continuous attendance.
- Cancel a morning or afternoon without times using the optional part field.
- Support reversible changes to a single lesson, visibility controls and optional lunch and A/B labels.
- Keep prior timetables and academies when a later validity period starts.

## 1.0.0-beta.4

- Support fixed or alternating weeks with an optional school holiday pause.
- Add an editable local exception calendar and seven indicators to each profile, including the date and reason for the next exception.
- Support one-off cancellations, replacements and additions from Calendar and actions.
- Preserve existing profile identifiers, weekly hours and official holiday sensors.

## 1.0.0-beta.3

- Collect the calendar name separately so setup and options share the same timetable fields and examples.
- Ask whether the school closes on Good Friday in a separate step, without a default for new profiles.
- Show titled guidance and three timetable examples in both setup and options, in English and French.
- Pick daily presets or enter custom hours without copying text from the description.
- Enter the optional weekly timetable directly during setup or edit it later alongside the academy. Detect public holidays per profile.
- Ask for the department only for Nancy-Metz and confirm Good Friday only for Moselle or Strasbourg.
- Configure weekly periods per profile. Existing calendars keep their settings.
- Add five attendance indicators, next school date, next start and end times and a translated reason for days without class.
- Recompute locally at Paris midnight and at every scheduled start and end.

## 1.0.0-beta.2

- Add four binary sensors for public holidays and official school bridges today and tomorrow.
- Choose standard or Alsace-Moselle holidays per profile, with a local Good Friday option.
- Cache public holidays separately by territory and keep school data available during public API failures.
- Add light and dark SV artwork and expose state-dependent icons directly on all 14 entities.
- Track last successful sync and staleness separately for each source and add two manual refresh buttons. The existing stale entity now tracks only school data.

## 1.0.0-beta.1 — 2026-12-31

First preview for Home Assistant Core 2026.12.4 or later.

### Added

- Configure independent profiles in English or French. Select an academy in metropolitan France (zones A, B or C) to detect its school zone.
- Check school holidays today and tomorrow with separate binary sensors. Both use Paris calendar dates and exclude the day classes resume.
- Share one daily download from the French Ministry of Education across profiles. After a restart or an outage, reuse the last valid snapshot. Dates outside known coverage stay unavailable.
- Display the academy, school zone and last successful sync. Flag data as stale after 72 hours without a successful sync.

### Validation

- [GitHub Actions](https://github.com/speedypidz/ha-french-school-calendar/actions/runs/52995760065) passed all nine unit tests and the Home Assistant Core 2026.12.4 integration test. The latter used the live ministry API, then restarted with a four-day-old cache and a simulated API outage.
- A manual installation on a separate Home Assistant instance confirmed the expected academy, zone, both holiday indicators and both diagnostic entities.

### Known limitations

- Coverage is limited to complete school years in zones A, B and C. Corsica and overseas territories are outside this preview.
- Holiday dates do not account for individual timetables, class hours or personal exceptions. There is no native calendar entity yet.

### Planned for beta 2

- Add separate indicators for territorial public holidays and official school bridge days.
