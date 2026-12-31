"""Start HA directly in a fresh directory, without a second custom integration."""

import asyncio
from datetime import datetime, timedelta, UTC
import json
import subprocess
import sys
from unittest.mock import patch

import aiohttp
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from homeassistant import bootstrap, config_entries, runner
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er


DOMAIN = "soluverde_school_calendar"


def check_icons(hass, entry):
    """Check icons sent to the frontend, independent of the current date."""
    registry = er.async_get(hass)
    coordinator = entry.runtime_data
    snapshot = coordinator.data
    specs = coordinator.entity_icons
    assert len(specs) == 23, specs
    for value in (False, True):
        overrides = {key: value for key, spec in specs.items() if "state" in spec}
        assert len(overrides) == 13
        coordinator.async_set_updated_data({**snapshot, **overrides})
        for key, spec in specs.items():
            domain = "binary_sensor" if key in overrides else "sensor"
            if key.startswith("refresh_"):
                domain = "button"
            entity_id = registry.async_get_entity_id(domain, DOMAIN, f"{entry.entry_id}_{key}")
            state = hass.states.get(entity_id)
            expected = spec["state"]["on"] if key in overrides and value else spec["default"]
            assert state.attributes.get("icon") == expected, (key, state, expected)
    coordinator.async_set_updated_data(snapshot)
    print("All 23 entity icons verified for both states", flush=True)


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
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"name": "Alex", "academy": "Paris"}
        )
        assert result["type"] == "create_entry", result
        entry = result["result"]
        assert entry.state == config_entries.ConfigEntryState.LOADED, entry.state
        assert entry.runtime_data.data["zone"] == "Zone C"
        assert len(hass.states.async_all("binary_sensor")) >= 7
        assert entry.runtime_data.public.synced
        assert entry.runtime_data.data["stale"] is False
        assert entry.runtime_data.data["school_today"] is None
        await check_buttons(hass, entry, attempts, offline)
        coordinator = entry.runtime_data
        with patch.object(coordinator.public, "synced", None):
            data = coordinator.snapshot()
            assert data["public_stale"] and not data["stale"]
            assert data["public_last_sync"] is None
        options = await hass.config_entries.options.async_init(entry.entry_id)
        assert options["type"] == "form", options
        configure = hass.config_entries.options.async_configure
        times = {"start": "08:30:00", "end": "11:30:00"}
        for values, expected in (
            (times, {"days": "missing_days"}),
            ({"days": ["monday"], "start": "08:30:00"}, {"end": "missing_time"}),
            ({"days": ["monday"], **times, "second_start": "11:00:00",
              "second_end": "12:00:00"}, {"second_start": "invalid_period"}),
        ):
            invalid = await configure(options["flow_id"], values)
            assert invalid["errors"] == expected, invalid
        review = await configure(options["flow_id"], {
            "days": ["monday", "thursday"], **times,
            "second_start": "13:30:00", "second_end": "16:30:00",
        })
        assert review["step_id"] == "week" and "monday" not in entry.options
        suggested = {str(k): k.description["suggested_value"]
                     for k in review["data_schema"].schema if k.description}
        assert suggested["monday"] == suggested["thursday"] == "08:30-11:30, 13:30-16:30"
        assert not suggested["friday"]
        invalid = await hass.config_entries.options.async_configure(
            options["flow_id"], {"region": "metropole", "monday": "13:00-11:00"}
        )
        assert invalid["errors"] == {"monday": "invalid_period"}, invalid
        for region in ("alsace_moselle", "metropole"):
            result = await hass.config_entries.options.async_configure(
                options["flow_id"], {"region": region, "monday": "08:30-11:30, 13:30-16:30",
                                     "friday": "09:00-12:00"}
            )
            assert result["type"] == "create_entry", result
            await hass.async_block_till_done()
            assert entry.runtime_data.region == region
            assert entry.runtime_data.public.synced, region
            if region == "alsace_moselle":
                options = await hass.config_entries.options.async_init(entry.entry_id)
                review = await configure(options["flow_id"], {})
                assert review["step_id"] == "week"
                previous = {str(k): k.description["suggested_value"]
                            for k in review["data_schema"].schema if k.description}
                assert previous["friday"] == "09:00-12:00"
        print("Guided time selectors, validation and weekly review verified", flush=True)
        check_icons(hass, entry)
        coordinator = entry.runtime_data
        assert len(coordinator.week[0]) == 2 and not coordinator.week[2]
        with patch.object(type(coordinator), "closure", return_value="school_day"):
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
