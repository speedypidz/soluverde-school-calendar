# SoluVerde – School Calendar

English · [Français](README.fr.md)

Home Assistant integration for French school calendars. The goal is to tell
automations when each student has class, including half days and exceptions.

## Development status

Target version **1.0.0-beta.1** for Home Assistant Core **2026.12.4** or later.
This initial repository contains project documentation only.

The first beta will provide academy selection, automatic zone lookup,
persistent offline data and school holiday sensors for today and tomorrow.
Source data comes from the [French Ministry of Education](https://www.data.gouv.fr/dataservices/api-calendrier-scolaire).

## Contributing

Use English for code, comments, commits and internal state values.
Keep the native Home Assistant translation files `translations/en.json`
and `translations/fr.json` in sync. Use fictional student profiles in tests.
