"""Start HA with a temporary test-only component. No user config is read."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

PROBE = """
from homeassistant import config_entries
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import callback

DOMAIN = 'school_probe'


async def async_setup(hass, config):
    async def check(event):
        print("Starting calendar setup", flush=True)
        try:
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
        except Exception:
            import traceback
            traceback.print_exc()
            hass.loop.create_task(hass.async_stop(1))
            raise
        from pathlib import Path
        await hass.async_add_executor_job(Path(hass.config.path("passed")).touch)
        hass.loop.create_task(hass.async_stop())

    hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, check)
    return True
"""


def run():
    with TemporaryDirectory() as folder:
        root = Path(folder)
        shutil.copytree("custom_components", root / "custom_components")
        probe = root / "custom_components" / "school_probe"
        probe.mkdir()
        (probe / "manifest.json").write_text(json.dumps({
            "domain": "school_probe", "name": "School test", "version": "1.0.0",
            "codeowners": [], "documentation": "https://github.com/speedypidz/soluverde-school-calendar",
        }))
        (probe / "__init__.py").write_text(PROBE)
        (root / "configuration.yaml").write_text(
            "homeassistant:\n  time_zone: Europe/Paris\nschool_probe:\n"
        )
        subprocess.run(
            [sys.executable, "-m", "homeassistant", "-c", folder, "--debug", "--skip-pip"],
            timeout=90, check=True,
        )
        assert (root / "passed").exists()


if __name__ == "__main__":
    run()
