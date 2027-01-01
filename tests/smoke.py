"""Start HA directly in a fresh directory, without a second custom integration."""

import asyncio
from datetime import date, datetime, timedelta, UTC
import json
import subprocess
import sys
from unittest.mock import patch

import aiohttp
from probatio.error import MultipleInvalid
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from homeassistant import bootstrap, config_entries, runner
from homeassistant.components.calendar import DATA_COMPONENT
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.translation import async_get_translations


DOMAIN = "soluverde_school_calendar"


def check_icons(hass, entry):
    """Check icons sent to the frontend, independent of the current date."""
    registry = er.async_get(hass)
    coordinator = entry.runtime_data
    snapshot = coordinator.data
    specs = coordinator.entity_icons
    assert len(specs) == 31, specs
    for value in (False, True):
        overrides = {key: value for key, spec in specs.items() if "state" in spec}
        assert len(overrides) == 15
        coordinator.async_set_updated_data({**snapshot, **overrides})
        for key, spec in specs.items():
            domain = "binary_sensor" if key in overrides else "sensor"
            if key == "school_calendar":
                domain = "calendar"
            if key.startswith("refresh_"):
                domain = "button"
            entity_id = registry.async_get_entity_id(domain, DOMAIN, f"{entry.entry_id}_{key}")
            state = hass.states.get(entity_id)
            expected = spec["state"]["on"] if key in overrides and value else spec["default"]
            assert state.attributes.get("icon") == expected, (key, state, expected)
    coordinator.async_set_updated_data(snapshot)
    print("All 31 entity icons verified for both states", flush=True)


async def check_buttons(hass, entry, attempts, offline):
    """Press each button through HA and verify source isolation."""
    coordinator = entry.runtime_data
    for key, host, stamp, other in (
        ("refresh_school", "data.education.gouv.fr", "last_sync", "public_last_sync"),
        ("refresh_public", "calendrier.api.gouv.fr", "public_last_sync", "last_sync"),
    ):
        before = coordinator.data.copy()
        count = len(attempts)
        entity_id = er.async_get(hass).async_get_entity_id(
            "button", DOMAIN, f"{entry.entry_id}_{key}"
        )
        try:
            await hass.services.async_call(
                "button", "press", {"entity_id": entity_id}, blocking=True
            )
        except HomeAssistantError as exc:
            assert offline and exc.translation_key == "refresh_failed", exc
            assert coordinator.data == before
        else:
            assert not offline and coordinator.data[stamp] > before[stamp]
        assert coordinator.data[other] == before[other]
        assert len(attempts) == count + 1 and host in str(attempts[-1])
    print(f"Independent refresh buttons verified, offline={offline}", flush=True)


async def check(folder, offline):
    attempts = []
    original = aiohttp.ClientSession.get

    def request(session, url, **kwargs):
        if any(host in str(url) for host in ("data.education.gouv.fr", "calendrier.api.gouv.fr")):
            attempts.append(url)
            if offline:
                raise aiohttp.ClientConnectionError("Simulated ministry outage")
        return original(session, url, **kwargs)

    with patch.object(aiohttp.ClientSession, "get", request):
        await start(folder, offline, attempts)


async def start(folder, offline, attempts):
    hass = await bootstrap.async_setup_hass(
        runner.RuntimeConfig(config_dir=folder, skip_pip=True, verbose=True)
    )
    assert hass is not None
    try:
        await hass.async_start()
        if offline:
            entries = hass.config_entries.async_entries(DOMAIN)
            assert len(entries) == 1
            entry = entries[0]
            assert entry.state == config_entries.ConfigEntryState.LOADED, entry.state
            assert len(entry.runtime_data.rows) == 1
            assert entry.runtime_data.data["exception_today"]
            data = entry.runtime_data.data
            assert len(attempts) == 2 and data["stale"] and data["zone"] == "Zone C", data
            assert all(isinstance(data[key], bool) for key in (
                "school_holidays", "school_holidays_tomorrow", "school_bridge",
                "school_bridge_tomorrow", "public_holiday", "public_holiday_tomorrow"
            ))
            assert data["public_stale"] is False
            assert len(entry.runtime_data.week[0]) == 2 and not entry.runtime_data.week[2]
            await check_buttons(hass, entry, attempts, offline)
            print("Offline restart with stale cache succeeded", flush=True)
            return
        print("Opening the school calendar setup form", flush=True)
        result = await hass.config_entries.flow.async_init(
            "soluverde_school_calendar", context={"source": config_entries.SOURCE_USER}
        )
        assert result["type"] == "form", result
        assert set(map(str, result["data_schema"].schema)) == {"name"}
        flow = hass.config_entries.flow
        result = await flow.async_configure(result["flow_id"], {"name": "Alex"})
        assert result["step_id"] == "timetable"
        assert not hass.config_entries.async_entries(DOMAIN)
        for lang, monday in (("en", "Monday"), ("fr", "Lundi")):
            for category, step in (("config", "timetable"), ("options", "init")):
                labels = await async_get_translations(hass, lang, category, [DOMAIN])
                prefix = f"component.{DOMAIN}.{category}.step.{step}"
                assert labels[f"{prefix}.data.monday"] == monday
                assert "08:25-11:35, 13:25-16:35" in labels[f"{prefix}.data_description.academy"]
        result_fields = list(map(str, result["data_schema"].schema))
        assert result_fields[0] == "academy" and "name" not in result_fields
        setup_fields = set(result_fields)
        initial = {"academy": "Paris",
                   "monday": "08:25-11:35, 13:25-16:35", "wednesday": "08:25-11:35"}
        display = {"show_classes", "show_holidays", "show_public", "show_bridges",
                   "show_exceptions", "show_lunch", "show_weeks"}
        dates = {"valid_from", "valid_until"}
        assert display | dates <= setup_fields
        for day in setup_fields - {"academy", "alternating"} - display - dates:
            selector = result["data_schema"].schema[day]
            assert selector.config["custom_value"]
            assert initial["monday"] in selector.config["options"]
            assert selector("09:10-12:15") == "09:10-12:15"
        invalid = await hass.config_entries.flow.async_configure(
            result["flow_id"], {**initial, "monday": "11:35-08:25"}
        )
        assert invalid["errors"] == {"monday": "invalid_period"}, invalid
        suggested = {str(k): k.description["suggested_value"]
                     for k in invalid["data_schema"].schema if k.description}
        assert suggested["wednesday"] == initial["wednesday"]
        result = await hass.config_entries.flow.async_configure(result["flow_id"], initial)
        assert result["type"] == "create_entry", result
        entry = result["result"]
        assert entry.state == config_entries.ConfigEntryState.LOADED, entry.state
        assert entry.runtime_data.data["zone"] == "Zone C"
        assert len(hass.states.async_all("binary_sensor")) >= 7
        assert entry.runtime_data.public.synced
        assert entry.runtime_data.data["stale"] is False
        assert entry.options["monday"] == initial["monday"]
        assert [len(day) for day in entry.runtime_data.week] == [2, 0, 1, 0, 0, 0, 0]
        assert isinstance(entry.runtime_data.data["school_today"], bool)
        await check_buttons(hass, entry, attempts, offline)
        coordinator = entry.runtime_data
        with patch.object(coordinator.public, "synced", None):
            data = coordinator.snapshot()
            assert data["public_stale"] and not data["stale"]
            assert data["public_last_sync"] is None
        options = await hass.config_entries.options.async_init(entry.entry_id)
        assert options["type"] == "form", options
        assert result_fields == list(map(str, options["data_schema"].schema))
        configure = hass.config_entries.options.async_configure
        cleared = await configure(options["flow_id"], {"academy": "Paris"})
        assert cleared["type"] == "create_entry", cleared
        await hass.async_block_till_done()
        assert entry.runtime_data.data["school_today"] is None
        options = await hass.config_entries.options.async_init(entry.entry_id)
        assert options["step_id"] == "init"
        assert set(map(str, options["data_schema"].schema)) == {
            "academy", "monday", "tuesday", "wednesday", "thursday",
            "friday", "saturday", "sunday", "alternating", *display, *dates,
        }
        invalid = await configure(options["flow_id"], {
            "academy": "Paris", "monday": "08:00-11:30, 11:00-12:00",
        })
        assert invalid["errors"] == {"monday": "invalid_period"}, invalid
        week = {"monday": "08:30-11:30, 13:30-16:30", "friday": "09:00-12:00"}
        for academy, region in (("Nancy-Metz", "alsace_moselle_no_friday"),
                                ("Corse", "metropole"),
                                ("Guadeloupe", "guadeloupe"),
                                ("Saint-Martin", "saint-martin"),
                                ("Saint-Barthélemy", "saint-barthelemy"),
                                ("Guyane", "guyane"),
                                ("Martinique", "martinique"),
                                ("Mayotte", "mayotte"),
                                ("La Réunion", "la-reunion"),
                                ("Saint-Pierre-et-Miquelon", "saint-pierre-et-miquelon"),
                                ("Nouvelle-Calédonie", "nouvelle-caledonie"),
                                ("Polynésie française (écoles et CJA)", "polynesie-francaise"),
                                ("Polynésie française (collèges et lycées)", "polynesie-francaise"),
                                ("Wallis-et-Futuna", "wallis-et-futuna"),
                                ("Paris", "metropole")):
            values = {"academy": academy, **week}
            result = await configure(options["flow_id"], values)
            if academy == "Nancy-Metz":
                assert result["step_id"] == "department"
                result = await configure(options["flow_id"], {"department": "57"})
                assert result["step_id"] == "good_friday"
                assert entry.runtime_data.academy == "Paris"
                result = await configure(options["flow_id"], {"good_friday": "open"})
            assert result["type"] == "create_entry", result
            await hass.async_block_till_done()
            assert entry.runtime_data.academy == academy
            assert entry.runtime_data.region == region
            assert entry.runtime_data.public.synced, region
            if academy not in ("Nancy-Metz", "Paris"):
                expected = {"Saint-Martin": "Guadeloupe", "Saint-Barthélemy": "Guadeloupe",
                            "La Réunion": "Réunion"}.get(academy, academy)
                assert entry.runtime_data.data["zone"] == expected, academy
                assert entry.runtime_data.public.area == region
                if academy == "Wallis-et-Futuna":
                    assert entry.runtime_data.day(date(2027, 2, 15)).status("holiday") is None
                else:
                    assert entry.runtime_data.data["school_holidays"] is not None
                assert "department" not in entry.options
                options = await hass.config_entries.options.async_init(entry.entry_id)
            if academy == "Nancy-Metz":
                options = await hass.config_entries.options.async_init(entry.entry_id)
                previous = {str(k): k.description["suggested_value"]
                            for k in options["data_schema"].schema if k.description}
                assert previous["friday"] == week["friday"]
                assert week["friday"] in options["data_schema"].schema["monday"].config["options"]
                assert entry.options["department"] == "57"
        assert "department" not in entry.options
        flow = hass.config_entries.flow
        local = await flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
        local = await flow.async_configure(local["flow_id"], {"name": "alex"})
        assert local["errors"] == {"name": "duplicate_name"}
        local = await flow.async_configure(local["flow_id"], {"name": "Test"})
        assert local["step_id"] == "timetable"
        local = await flow.async_configure(local["flow_id"], {
            "academy": "Strasbourg", "alternating": True, **week,
        })
        assert local["step_id"] == "week_b"
        assert next(k for k in local["data_schema"].schema if k == "monday").description[
            "suggested_value"] == week["monday"]
        local = await flow.async_configure(local["flow_id"], {
            "anchor": "2027-01-04", "tuesday": "10:00-12:00", "pause": False,
        })
        assert local["step_id"] == "good_friday"
        assert set(map(str, local["data_schema"].schema)) == {"good_friday"}
        try:
            local["data_schema"]({})
        except MultipleInvalid as exc:
            assert "good_friday" in str(exc)
        else:
            raise AssertionError("Good Friday must be explicitly selected")
        assert len(hass.config_entries.async_entries(DOMAIN)) == 1
        local = await flow.async_configure(local["flow_id"], {"good_friday": "closed"})
        second = local["result"]
        assert second.runtime_data.region == "alsace_moselle"
        assert second.runtime_data.rotation().label(datetime(2027, 1, 11).date()) == "B"
        assert second.options["week_b"] == {"tuesday": "10:00-12:00"}
        assert second.options["monday"] == week["monday"]
        edit = await hass.config_entries.options.async_init(second.entry_id)
        confirm = await configure(edit["flow_id"], {"academy": "Strasbourg", **week})
        assert confirm["step_id"] == "week_b", confirm
        suggestions = {str(k): k.description["suggested_value"]
                       for k in confirm["data_schema"].schema if k.description}
        assert suggestions["tuesday"] == "10:00-12:00"
        assert suggestions["anchor"] == "2027-01-04"
        confirm = await configure(edit["flow_id"], {
            "anchor": "2027-01-04", "tuesday": "10:00-12:00", "pause": True,
        })
        assert confirm["step_id"] == "good_friday"
        assert second.runtime_data.region == "alsace_moselle"
        await configure(edit["flow_id"], {"good_friday": "open"})
        await hass.async_block_till_done()
        assert second.runtime_data.region == "alsace_moselle_no_friday"
        assert second.options["friday"] == week["friday"]
        assert entry.runtime_data.region == "metropole"
        registry = er.async_get(hass)
        calendar_id = registry.async_get_entity_id("calendar", DOMAIN, f"{entry.entry_id}_school_calendar")
        assert calendar_id and hass.states.get(calendar_id)
        today = entry.runtime_data.source.today()
        target = {"entity_id": calendar_id}
        await hass.services.async_call(DOMAIN, "add_exception", {
            **target, "day": today.isoformat(), "reason": "School closure",
        }, blocking=True)
        assert entry.runtime_data.data["absence_reason"] == "cancelled"
        assert not second.runtime_data.data["exception_today"]
        calendar = hass.data[DATA_COMPONENT].get_entity(calendar_id)
        now = datetime.now(UTC)
        listed = await calendar.async_get_events(hass, now - timedelta(days=1), now + timedelta(days=1))
        listed = [e for e in listed if e.summary == "School closure"]
        assert len(listed) == 1 and listed[0].all_day and listed[0].uid
        uid = listed[0].uid
        assert hass.states.get(calendar_id).attributes["uid"] == uid
        assert hass.states.get(calendar_id).attributes["exception_summary"] == "School closure"
        await calendar.async_update_event(uid, {
            "summary": "Trip", "dtstart": datetime.combine(today, datetime.min.time(), UTC)
            + timedelta(hours=7), "dtend": datetime.combine(today, datetime.min.time(), UTC)
            + timedelta(hours=9),
        })
        assert entry.runtime_data.data["school_today"]
        assert entry.runtime_data.data["exception_reason"] == "Trip"
        await hass.services.async_call(DOMAIN, "remove_exception", {**target, "uid": uid}, blocking=True)
        assert not entry.runtime_data.rows
        await hass.services.async_call("calendar", "create_event", {
            **target, "summary": "Strike", "start_date": today.isoformat(),
            "end_date": (today + timedelta(days=2)).isoformat(),
        }, blocking=True)
        assert entry.runtime_data.data["exception_tomorrow"]
        assert entry.runtime_data.data["next_exception_reason"] is None
        future = today + timedelta(days=3)
        await hass.services.async_call(DOMAIN, "add_exception", {
            **target, "day": future.isoformat(), "reason": "School trip",
        }, blocking=True)
        reason_id = registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_next_exception_reason")
        assert entry.runtime_data.data["next_exception"] == future
        assert hass.states.get(reason_id).state == "School trip"
        assert second.runtime_data.data["next_exception_reason"] is None
        await hass.services.async_call(DOMAIN, "remove_exception", {
            **target, "mode": "next",
        }, blocking=True)
        assert entry.runtime_data.data["next_exception"] is None
        await hass.services.async_call(DOMAIN, "remove_exception", {
            **target, "day": today.isoformat(), "part": "morning",
        }, blocking=True)
        assert entry.runtime_data.day(today).exceptions[0].start.hour == 12
        assert entry.runtime_data.data["exception_tomorrow"]
        await hass.services.async_call(DOMAIN, "clear_exceptions", {
            **target, "confirm": True,
        }, blocking=True)
        assert not entry.runtime_data.events
        assert hass.states.get(reason_id).state == "unavailable"
        assert entry.runtime_data.data["next_exception"] is None
        # Edit one generated lesson and delete another. The overrides are reversible.
        start = datetime(2027, 1, 4, tzinfo=UTC)
        end = start + timedelta(hours=22)
        async def classes():
            events = await calendar.async_get_events(hass, start, end)
            return [e for e in events if e.uid.startswith("class:")]

        with patch("custom_components.soluverde_school_calendar.coordinator.lookup", return_value=("A", False)):
            entry.runtime_data.day.cache_clear()
            profile = entry.runtime_data
            record = profile.record(start.date())
            usual = record["week"]
            continuous = ((usual[0][0][0], usual[0][-1][1]),)
            with patch.dict(record, week=(continuous, *usual[1:])):
                profile.day.cache_clear()
                left, right = await classes()
                assert left.end == right.start and left.end.hour == 12
                assert len(profile.day(start.date()).periods) == 1
                await calendar.async_update_event(left.uid, {
                    "summary": "Early finish", "dtstart": left.start,
                    "dtend": left.end - timedelta(hours=1),
                })
                remaining, = await classes()
                assert (remaining.uid, remaining.start, remaining.end) == (
                    right.uid, right.start, right.end
                )
                assert len(profile.day(start.date()).periods) == 2
                await calendar.async_delete_event(profile.day(start.date()).exceptions[0].uid)
                assert [e.uid for e in await classes()] == [left.uid, right.uid]
            profile.day.cache_clear()
            morning, afternoon = await classes()
            assert morning.start.hour == 8 and afternoon.start.hour == 13
            gap = await calendar.async_get_events(hass, morning.end, afternoon.start)
            assert all(e.all_day for e in gap)
            with patch.object(entry.runtime_data, "options", {
                "show_lunch": True, "show_classes": False,
            }):
                lunch = await calendar.async_get_events(hass, morning.end, afternoon.start)
                assert any(e.uid.startswith("info:lunch:") for e in lunch)
                assert not await classes()
                with patch("homeassistant.util.dt.utcnow", return_value=start + timedelta(hours=8)):
                    assert entry.runtime_data.snapshot()["in_class"]
            absence = {**target, "day": "2027-01-04", "part": "morning", "reason": "Absent"}
            for invalid, error in (
                ({"mode": "add"}, "add_missing_times"),
                ({"mode": "replace", "start": "08:00:00"}, "replace_missing_times"),
                ({"mode": "add", "start": "08:00:00", "end": "10:00:00"}, "cancel_fields_only"),
                ({"mode": "cancel", "start": "08:00:00"}, "cancel_with_times"),
                ({"mode": "cancel", "last_day": "2027-01-05"}, "invalid_cancel_range"),
            ):
                try:
                    await hass.services.async_call(
                        DOMAIN, "add_exception", {**absence, **invalid}, blocking=True
                    )
                except HomeAssistantError as exc:
                    assert exc.translation_key == error, exc
                else:
                    raise AssertionError(f"Expected {error}")
                assert not profile.rows
            await hass.services.async_call(
                DOMAIN, "add_exception", {**absence, "mode": "cancel"}, blocking=True
            )
            assert [e.uid for e in await classes()] == [afternoon.uid]
            slot = entry.runtime_data.day(start.date())
            assert slot.periods == ((afternoon.start, afternoon.end),)
            assert slot.exceptions[0].end.hour == 12
            await calendar.async_delete_event(slot.exceptions[0].uid)
            await calendar.async_create_event(summary="Trip", dtstart=morning.start, dtend=afternoon.end)
            split = entry.runtime_data.day(start.date())
            assert len(split.exceptions) == 2 and split.exceptions[0].end.hour == 12
            assert split.periods == ((morning.start, afternoon.end),)
            await calendar.async_delete_event(split.exceptions[0].uid)
            assert [e.uid for e in await classes()] == [morning.uid]
            await calendar.async_delete_event(split.exceptions[1].uid)
            await calendar.async_delete_event(morning.uid)
            assert [e.uid for e in await classes()] == [afternoon.uid]
            await calendar.async_update_event(afternoon.uid, {
                "summary": "Workshop", "dtstart": afternoon.start,
                "dtend": afternoon.end - timedelta(hours=1),
            })
            assert not await classes()
            with patch("homeassistant.util.dt.utcnow", return_value=start + timedelta(hours=8)):
                changed = entry.runtime_data.snapshot()
                assert not changed["school_morning"] and changed["school_afternoon"]
                assert changed["next_end"].hour == 15
            for event_id in list(entry.runtime_data.rows):
                await calendar.async_delete_event(event_id)
            assert len(await classes()) == 2
        entry.runtime_data.day.cache_clear()
        from zoneinfo import ZoneInfo
        with patch("homeassistant.util.dt.get_default_time_zone", return_value=ZoneInfo("Indian/Reunion")):
            with patch("homeassistant.util.dt.utcnow", return_value=datetime(2027, 1, 3, 21, tzinfo=UTC)):
                assert profile.source.today() == start.date()
                profile.snapshot()
                assert profile.day(start.date()).events[0].start.utcoffset() == timedelta(hours=4)
        profile.snapshot()
        new_year = datetime(2027, 1, 1, 10, tzinfo=UTC)
        closures = await calendar.async_get_events(hass, new_year, new_year + timedelta(hours=1))
        assert {"info:public:2027-01-01", "info:holiday:2027-01-01"} <= {e.uid for e in closures}
        assert not any(e.uid.startswith("class:") for e in closures)
        try:
            await calendar.async_delete_event("info:holiday:2027-01-01")
        except HomeAssistantError:
            pass
        else:
            raise AssertionError("Official events must stay read-only")
        edit = await hass.config_entries.options.async_init(second.entry_id)
        invalid = await configure(edit["flow_id"], {
            "academy": "Strasbourg", "valid_from": "2027-09-01", "valid_until": "2027-08-31",
        })
        assert invalid["errors"] == {"valid_until": "invalid_dates"}
        result = await configure(edit["flow_id"], {
            "academy": "Paris", "valid_from": "2027-09-01", "valid_until": "2028-07-01",
            "monday": "10:00-11:00", "alternating": False, "show_classes": False,
        })
        assert result["type"] == "create_entry", result
        await hass.async_block_till_done()
        assert second.runtime_data.record(start.date())["academy"] == "Strasbourg"
        assert second.runtime_data.record(datetime(2027, 9, 1).date())["academy"] == "Paris"
        assert second.options["history"][0]["week_b"]["tuesday"] == "10:00-12:00"
        await hass.config_entries.async_remove(second.entry_id)
        print("Weekly timetable and local holiday options verified", flush=True)
        check_icons(hass, entry)
        coordinator = entry.runtime_data
        assert len(coordinator.week[0]) == 2 and not coordinator.week[2]
        with patch("custom_components.soluverde_school_calendar.coordinator.lookup", return_value=("A", False)):
            coordinator.day.cache_clear()
            with patch("homeassistant.util.dt.utcnow", return_value=datetime(2027, 1, 4, 8, tzinfo=UTC)):
                data = coordinator.snapshot()
            assert data["in_class"] and not data["school_tomorrow"]
            assert data["next_school_day"].isoformat() == "2027-01-08"
            coordinator.async_set_updated_data(data)
            registry = er.async_get(hass)
            for key in ("next_school_day", "next_start", "next_end", "absence_reason"):
                entity_id = registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_{key}")
                assert hass.states.get(entity_id).state not in ("unknown", "unavailable")
        print("Timetable options and class states verified", flush=True)
        await hass.services.async_call(DOMAIN, "add_exception", {
            **target, "day": today.isoformat(), "last_day": (today + timedelta(days=1)).isoformat(),
            "reason": "Persistence test",
        }, blocking=True)
        assert await hass.config_entries.async_unload(entry.entry_id)
        print("Calendar setup and unload succeeded", flush=True)
    finally:
        await hass.async_stop()


def run():
    with TemporaryDirectory() as folder:
        root = Path(folder)
        shutil.copytree("custom_components", root / "custom_components")
        (root / "configuration.yaml").write_text(
            "homeassistant:\n  time_zone: Europe/Paris\n"
        )
        command = [sys.executable, "-m", "tests.smoke", folder]
        subprocess.run(command + ["online"], check=True, timeout=90)
        for suffix in (".calendar", ".public.metropole"):
            cache = root / ".storage" / (DOMAIN + suffix)
            snapshot = json.loads(cache.read_text())
            snapshot["data"]["synced"] = (datetime.now(UTC) - timedelta(days=4 if suffix == ".calendar" else 2)).isoformat()
            cache.write_text(json.dumps(snapshot))
        subprocess.run(command + ["offline"], check=True, timeout=90)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        run()
    else:
        asyncio.run(check(sys.argv[1], sys.argv[2] == "offline"),
                    loop_factory=runner.create_event_loop)
