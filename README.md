# French School Calendar

English · [Français](README.fr.md)

> SoluVerde developed this integration with help from ChatGPT for design, coding, testing and documentation.

Home Assistant integration for French school calendars. The goal is to tell
automations when each student has class, including half days and exceptions.

<!-- ha-marketplace:exclude-start -->
[![Open in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=speedypidz&repository=ha-french-school-calendar&category=integration)

Open the link with an administrator account connected to GitHub. Install the integration, restart Home Assistant and follow [setup](#setup) from step 2.
<!-- ha-marketplace:exclude-end -->

## Compatibility and coverage

Version **1.0.0** for Home Assistant Core **2026.12.4** or later.
This version covers zones A, B, C, Corsica and eleven overseas territories (partial coverage). It reports official
holiday dates, excluding bridges, from local midnight up to but excluding
the return date.
Source data comes from the [French Ministry of Education](https://www.data.gouv.fr/dataservices/api-calendrier-scolaire).

### Local school calendars

Choose the territory under **Academy or territory**. These dates ship with the
integration. Refreshing ministry data does not extend them. The public holiday
feeds refresh independently and local rules fill missing holidays.
Use the school's time zone in Home Assistant. Dates outside coverage are unknown.

| Territory | Verified dates (inclusive) | Detail |
| --- | --- | --- |
| Saint-Pierre-et-Miquelon | 2 Sep 2026 – 1 Sep 2027 | School bridge on 7 May 2027 |
| French Polynesia | 11 Aug 2026 – 23 Aug 2027 | Summer starts 3 July for écoles et CJA and 4 July for collèges et lycées |
| New Caledonia | 19 Dec 2026 – 13 Feb 2028 | Pupils return on 15 February 2027 |
| Wallis-et-Futuna | 16 Feb – 31 Dec 2026 | 2027 school dates pending. Public holidays remain available. |

[Saint-Pierre-et-Miquelon](https://www.ac-spm.fr/spip.php?article54=) ·
[SPM 2027](https://www.ac-spm.fr/spip.php?article61=) ·
[Polynésie](https://eps.education.pf/calendrier-scolaire/cal-scolaire/) ·
[Nouvelle-Calédonie](https://www.ac-noumea.nc/spip.php?id_article=24&page=imprimer) ·
[Wallis-et-Futuna](https://data.ac-wf.wf/Calendrier-scolaire-2025.html) ·
[NC – 24/09](https://leginova.gouv.nc/textes-consolides/arrete-hcr-3893-t-du-02-05-1991) ·
[WF – art. 50](https://www.wallis-et-futuna.gouv.fr/contenu/telechargement/14506/119308/file/AIT%20avec%20signature%20-%20MAJ%20DU%2020%20-03-2025.pdf)

### Overseas calendars for 2026–27

Choose **Academy or territory**. For Saint-Martin or Saint-Barthélemy, select the
island itself to use its own public holidays. Both share the Guadeloupe school zone.
Mid-Lent on 4 March 2027 is a school closure in Guadeloupe and Saint-Martin only.
The school bridge sensor includes local closures. Use the local Home Assistant time zone.

The integration checks the ministry feed against the following academic calendars.
[Guadeloupe](https://www.ac-guadeloupe.fr/media/21487/download) includes the two islands.
[Martinique](https://www.ac-martinique.fr/le-calendrier-scolaire-121727) has separate
March and April breaks. [French Guiana](https://www.ac-guyane.fr/le-calendrier-scolaire-121444)
starts its Ascension break on 30 April. [Réunion](https://www.ac-reunion.fr/le-calendrier-scolaire)
and [Mayotte](https://www.education.gouv.fr/calendrier-scolaire-100148) start in August.

Coverage ends after 3 July 2027 unless a validated return date is available.
Mayotte currently has coverage through 22 August 2027. Later years require a
new calendar review. Missing coverage leaves school holiday status unknown.

### Corsica

Select **Corse** in the academy list. The national public holiday calendar applies.
The [academy calendar](https://www.ac-corse.fr/calendrier-scolaire-122048)
confirms the four breaks and the start of summer on 3 July 2027. Until the ministry
publishes the summer interval, coverage stops after that date. Local school closures
missing from the export can be entered as exceptions.

## Upgrade and weekly timetable

**Beta users need a fresh installation.** Back up Home Assistant and record schedules,
rotations and exceptions before removing the old integration entries and files.
Install French School Calendar, restart Home Assistant and recreate the profiles.
There is no automatic migration. Update actions to use `french_school_calendar`
and check entity IDs in automations and dashboards.

The time zone in **Settings → System → General** sets local dates, noon and class times.
Exceptions retain their wall-clock times. Restart after changing time zone. Mainland school
holidays keep their official French dates.

Use non-overlapping local times between 03:00 and 23:59, for example
`08:25-11:35, 13:25-16:35`. Leave days without classes blank.
With no timetable or current or future events, the nine class entities are unavailable.

- School today and tomorrow combine the weekly schedule with school holidays,
  public holidays and bridges. Use an explicit `on` condition in automations.
- Morning and afternoon refer to periods before and after noon. In class now
  is scheduled attendance, including the start and excluding the end.
- Next school day excludes today. Next class start and end are independently
  the next future boundaries, including after lunch. Predictions stop at missing
  coverage or 366 days. Unknown results are unavailable.
- The reason for no classes prioritizes unscheduled days, then school holidays,
  public holidays and bridges. It shows School day on days with classes.

## Alternating weeks

In **Configure**, enable **Alternate weeks A and B**.
The displayed times become week A. Choose any date in week A and adjust week B.
Week B initially copies week A. Clear days without classes. Turning rotation off keeps A
and removes B when saved.

Weeks change on Mondays, including across New Year. With pause enabled, a full Monday
through Friday school holiday does not advance the cycle. Use a recent reference date.
Missing holiday coverage can make the cycle unavailable. Week sensors refer to the current
and following calendar weeks.

## Individual school calendar

Open **Calendar** and select the child's school calendar. The APIs supply school holidays,
bridges and public holidays. The calendar applies the valid timetable and exceptions.
Attendance, upcoming classes and reasons use these same events. Sync diagnostics monitor
the feeds directly. The calendar state includes all visible events, including holidays.
Use **In class now** for attendance.

### Morning and afternoon

Keep entering hours as usual. A continuous `08:25-16:35` day creates two independently
editable events from 08:25 to 12:00 and 12:00 to 16:35 local time. Attendance stays on
at noon and the next end remains 16:35. Real gaps are preserved. A 09:00-11:00 replacement
only affects the morning. An addition or replacement crossing noon creates two separate
exceptions. Remove both to restore the original timetable.

### Prepare a new school year

1. Open **Configure** and enter the new academy and hours.
2. Set **Valid from**. For example, 1 September 2027 retains the previous schedule through
   31 August at the latest. Any earlier end date still applies.
3. Set **Valid through** to the last included day or leave it blank.
4. Save and compare a week on each side of the change.

A later start archives the earlier timetable, including its academy and A/B rules. Keeping the
same start or leaving both starts empty edits the latest version for its entire period.
Archived periods are read-only in the form. Outside a period only manual classes can occur.
History uses available official data and cannot recover schedules overwritten before this upgrade.

### Display and edits

In **Configure**, toggle classes, school holidays, public holidays, bridges and exceptions.
Optional lunch breaks span noon. A/B labels appear on Mondays. Visibility does not affect
attendance sensors. Labels, breaks and official closures are read-only.

- Edit a class in **Calendar** to change just that period on that date.
- Delete a class to create a “Class cancelled” exception. Other periods remain scheduled.
- Delete the exception to restore the usual class. To move it to another date, cancel it
  and create a new event starting with `+`.
- Hiding exceptions does not undo cancellations.

### Create an exception

In **Calendar**, create an event in the child’s **School calendar** calendar.
Use local time. Recurring events are unsupported.

| Example title | Period | Effect |
| --- | --- | --- |
| Strike | All day, one or more days | Cancel all classes |
| Field trip | 09:00-15:00 | Replace both half-days |
| + Catch-up | Saturday 10:00–11:00 | Add a class |

All-day cancellations take priority. Replacements in the same half-day combine.
Additions extend that schedule. Overlapping periods merge. Each timed event must stay on one
local day from 03:00. An exceptional class can override official closures without changing
the holiday sensors. Remove the event to restore normal hours.

Sensors report exceptions today and tomorrow and today's reason.
**Next exception** and **Reason for next exception** show the date and reason for the first
event starting after today. On the same date, all-day events come first, then the earliest
timed event. Both sensors are unavailable when there are no future events.

Titles are visible in Home Assistant and may be recorded in history. Keep them generic.
Events are stored locally until the event or profile is removed.

### Actions

In **Developer tools → Actions**, switch to YAML mode. Copy one block at a time and replace `calendar.alex_school_calendar` with the child’s calendar entity ID. Adjust the dates before running the action.

**For a morning absence**, choose **Absence or class cancellation** (`cancel`) and **Morning** (`part: morning`). Leave both times blank. **Extra class** (`add`) adds teaching time. Both this option and **Change class hours** (`replace`) require start and end times.

**An all-day cancellation requires no times.** Only `day` and `reason` are required in `data`. Use a short reason that can appear in the calendar and history.

| Goal | Mode | Fields in addition to `day` and `reason` |
| --- | --- | --- |
| Cancel one day | `cancel` by default | None |
| Cancel several days | `cancel` | `last_day` inclusive |
| Cancel one half-day | `cancel` | `part: morning` or `part: afternoon` |
| Replace affected half-days | `replace` | `start` and `end` |
| Add a period | `add` | `start` and `end` |

Timed events start at 03:00 or later and end on the same day in local time. All-day cancellations take priority over timed events.

#### Cancel one day without times

All classes on Monday 11 January are cancelled. The usual schedule resumes the next day.

```yaml
action: french_school_calendar.add_exception
target:
  entity_id: calendar.alex_school_calendar
data:
  day: "2027-01-11"
  reason: "Strike"
```

#### Cancel today’s classes

Home Assistant evaluates the date when the action runs.

```yaml
action: french_school_calendar.add_exception
target:
  entity_id: calendar.alex_school_calendar
data:
  day: "{{ now().date().isoformat() }}"
  reason: "Absent"
```

#### Cancel consecutive days

This covers 18, 19 and 20 January. Omit both `start` and `end`.

```yaml
action: french_school_calendar.add_exception
target:
  entity_id: calendar.alex_school_calendar
data:
  mode: "cancel"
  day: "2027-01-18"
  last_day: "2027-01-20"
  reason: "School closure"
```

#### Cancel the afternoon only

Use `morning` or `afternoon`. Omit times and `last_day`. The other half stays unchanged.

```yaml
action: french_school_calendar.add_exception
target:
  entity_id: calendar.alex_school_calendar
data:
  mode: cancel
  part: afternoon
  day: "2027-01-21"
  reason: "Absence"
```

#### Replace morning classes only

```yaml
action: french_school_calendar.add_exception
target:
  entity_id: calendar.alex_school_calendar
data:
  mode: replace
  day: "2027-01-21"
  reason: "Workshop"
  start: "09:00:00"
  end: "11:00:00"
```

#### Add a Saturday class

The workshop on Saturday 9 January extends any existing schedule. The action adds the `+` prefix automatically.

```yaml
action: french_school_calendar.add_exception
target:
  entity_id: calendar.alex_school_calendar
data:
  mode: "add"
  day: "2027-01-09"
  reason: "Workshop"
  start: "09:00:00"
  end: "11:00:00"
```

#### Remove without an ID

Restore the morning of January 8 while preserving any afternoon absence. Omit `part` for the
day or use `afternoon` for the afternoon. If multiple exceptions match, nothing is removed.
Choose the event in **Calendar** or specify a half-day. Display filters do not restrict matching.

```yaml
action: french_school_calendar.remove_exception
target:
  entity_id: calendar.alex_school_calendar
data:
  day: "2027-01-08"
  part: morning
```

Restore Thursday and Friday of one absence, keeping earlier days. The last day is included.

```yaml
action: french_school_calendar.remove_exception
target:
  entity_id: calendar.alex_school_calendar
data:
  day: "2027-01-07"
  last_day: "2027-01-08"
```

Check the next reason before removing the first exception starting after today. This removes the whole event, including all days of a multi-day absence.

```yaml
action: french_school_calendar.remove_exception
target:
  entity_id: calendar.alex_school_calendar
data:
  mode: next
```

#### Remove one exception

Find the calendar in **Developer tools → States**. The `uid` attribute refers to the first current or upcoming exception. Check `exception_summary` and `exception_start` before using it. The main calendar title can refer to a class. For another event, open it directly in **Calendar**.

```yaml
action: french_school_calendar.remove_exception
target:
  entity_id: calendar.alex_school_calendar
data:
  uid: "REPLACE_WITH_UID"
```

#### Clear all exceptions for one child

**This deletes every past and future exception in the targeted calendar.** Check the entity ID before confirming. Weekly schedules and A/B rotation are preserved.

```yaml
action: french_school_calendar.clear_exceptions
target:
  entity_id: calendar.alex_school_calendar
data:
  confirm: true
```

## Calendar sources

Four binary sensors report public holidays
and official school bridges separately for today and tomorrow. A bridge with
identical start and end timestamps covers one day. Longer intervals exclude
the end date and may overlap public holidays. Neither changes the school
holiday sensor used by Heating Manager.

Under **Settings → Devices & services → French School Calendar → Configure**
choose each child’s academy. Public holidays are automatic. For Nancy-Metz,
submit and select the school’s department. For Moselle and Strasbourg,
a separate screen asks whether the school closes on Good Friday. Select Yes or No to save the profile.

The [government public holiday API](https://calendrier.api.gouv.fr/jours-feries/)
has a separate daily cache per region. Without a cached response, a public
holiday outage leaves the holiday values and their sync time unavailable.

## Diagnostics

Each source has a last successful sync time, a warning after 72 hours without
success (or immediately if never synced) and a refresh button. A button skips
the daily wait for that source only. All profiles sharing it update together.
A failed attempt keeps the previous timestamp and cached data.

## Setup

1. For manual installation, copy `custom_components/french_school_calendar` to the same path under
   your HA configuration directory. Restart Home Assistant.
2. Open **Settings → Devices & services → Add integration → French School Calendar**.
3. Enter a unique profile name and click **Submit**. On the next screen, choose an academy and pick a preset for each day or enter your own times. Leave days without classes blank. Use **Add service** for another child and **Configure** to edit a profile.
4. Check the academy, zone, six binary calendar indicators and the four diagnostics and two buttons.
   Verify a school day and a holiday before enabling automations.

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

## License

Copyright © 2026–2027 Nicolas Davesne (SoluVerde).

French School Calendar is licensed under the [GNU General Public License, version 3 only](LICENSE)
(`GPL-3.0-only`). The software is distributed without warranty, to the extent permitted by law.
