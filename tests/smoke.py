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


DOMAIN = "soluverde_school_calendar"


async def check(folder, offline):
    attempts = []
    original = aiohttp.ClientSession.get

    def request(session, url, **kwargs):
        if offline and any(host in str(url) for host in ("data.education.gouv.fr", "calendrier.api.gouv.fr")):
            attempts.append(url)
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
        options = await hass.config_entries.options.async_init(entry.entry_id)
        assert options["type"] == "form", options
        for region in ("alsace_moselle", "metropole"):
            result = await hass.config_entries.options.async_configure(
                options["flow_id"], {"region": region}
            )
            assert result["type"] == "create_entry", result
            await hass.async_block_till_done()
            assert entry.runtime_data.region == region
            assert entry.runtime_data.public.synced, region
            if region == "alsace_moselle":
                options = await hass.config_entries.options.async_init(entry.entry_id)
        assert len(hass.states.async_all("sensor")) >= 3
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
            snapshot["data"]["synced"] = (datetime.now(UTC) - timedelta(days=4)).isoformat()
            cache.write_text(json.dumps(snapshot))
        subprocess.run(command + ["offline"], check=True, timeout=90)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        run()
    else:
        asyncio.run(check(sys.argv[1], sys.argv[2] == "offline"),
                    loop_factory=runner.create_event_loop)
