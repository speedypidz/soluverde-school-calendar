"""Start HA directly in a fresh directory, without a second custom integration."""

import asyncio
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from homeassistant import bootstrap, config_entries, runner


async def check(folder):
    hass = await bootstrap.async_setup_hass(
        runner.RuntimeConfig(config_dir=folder, skip_pip=True, verbose=True)
    )
    assert hass is not None
    try:
        await hass.async_start()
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
        assert len(hass.states.async_all("binary_sensor")) >= 3
        assert len(hass.states.async_all("sensor")) >= 3
        assert await hass.config_entries.async_unload(entry.entry_id)
        print("Calendar setup and unload succeeded", flush=True)
    finally:
        await hass.async_stop()


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        root = Path(folder)
        shutil.copytree("custom_components", root / "custom_components")
        (root / "configuration.yaml").write_text(
            "homeassistant:\n  time_zone: Europe/Paris\n"
        )
        asyncio.run(check(folder), loop_factory=runner.create_event_loop)
