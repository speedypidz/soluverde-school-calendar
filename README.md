# SoluVerde – School Calendar

English · [Français](README.fr.md)

> SoluVerde developed this integration with help from ChatGPT for design, coding, testing and documentation.

Home Assistant integration for French school calendars. The goal is to tell
automations when each student has class, including half days and exceptions.

## Development status

Preview **1.0.0-beta.4** for Home Assistant Core **2026.12.4** or later.
This preview covers metropolitan zones A, B and C only. It reports official
holiday dates, excluding bridges, from midnight in Paris up to but excluding
the return date.
Source data comes from the [French Ministry of Education](https://www.data.gouv.fr/dataservices/api-calendrier-scolaire).

## Weekly timetable and upgrades

Replace the integration folder, restart HA and keep existing profiles. Each
profile has 30 entities. Open **Settings → Devices & services → SoluVerde – School Calendar → Configure**.
Edit the academy and all seven days on one form. Existing schedules are retained.
Use non-overlapping Paris times between 03:00 and 23:59, for example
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

Existing profiles keep their fixed schedule. In **Configure**, enable **Alternate weeks A and B**.
The displayed times become week A. Choose any date in week A and adjust week B.
Week B initially copies week A. Clear days without classes. Turning rotation off keeps A
and removes B when saved.

Weeks change on Mondays, including across New Year. With pause enabled, a full Monday
through Friday school holiday does not advance the cycle. Use a recent reference date.
Missing holiday coverage can make the cycle unavailable. Week sensors refer to the current
and following calendar weeks.

## Exception calendar

In **Calendar**, create an event in the child’s **School exceptions** calendar.
Use Paris time. Recurring events are unsupported.

| Example title | Period | Effect |
| --- | --- | --- |
| Strike | All day, one or more days | Cancel all classes |
| Field trip | 09:00–15:00 | Replace the day's schedule |
| + Catch-up | Saturday 10:00–11:00 | Add a class |

All-day cancellations take priority. Multiple replacements on the same day form the new schedule.
Additions extend that schedule. Overlapping periods merge. Each timed event must stay on one
Paris day from 03:00. An exceptional class can override official closures without changing
the holiday sensors. Remove the event to restore normal hours.

Sensors indicate exceptions today and tomorrow, today’s reason and the next start date after today.
Titles are visible in Home Assistant and may be recorded in history. Keep them generic.
Events are stored locally until the event or profile is removed.

### Actions

In **Developer tools → Actions**, target the child's calendar. Adjust the entity ID and date.

```yaml
action: soluverde_school_calendar.add_exception
target:
  entity_id: calendar.alex_school_exceptions
data:
  day: "2027-01-09"
  mode: add
  reason: "Atelier"
  start: "09:00:00"
  end: "11:00:00"
```

Use `add` or `replace` with start and end times. Use `cancel` without times and with an optional
inclusive `last_day`. Use `soluverde_school_calendar.remove_exception` with `uid` for one event. The calendar exposes the current or next event’s `uid` as an attribute.
Calling `soluverde_school_calendar.clear_exceptions` with `confirm: true` deletes all past and future
exceptions in the targeted calendar.

## Calendar sources

Four binary sensors report public holidays
and official school bridges separately for today and tomorrow. A bridge with
identical start and end timestamps covers one day. Longer intervals exclude
the end date and may overlap public holidays. Neither changes the school
holiday sensor used by Heating Manager.

Under **Settings → Devices & services → SoluVerde – School Calendar → Configure**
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

The existing stale entity now covers school data only. If you used an earlier
beta 2 build, combine both warnings with **OR** to keep monitoring both feeds.

## Manual installation

1. Copy `custom_components/soluverde_school_calendar` to the same path under
   your HA configuration directory. Restart Home Assistant.
2. Open **Settings → Devices & services → Add integration → SoluVerde – School Calendar**.
3. Enter a unique profile name and click **Submit**. On the next screen, choose an academy and pick a preset for each day or enter your own times. Leave days without classes blank. Use **Add service** for another child and **Configure** to edit a profile.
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
