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

DOMAIN = 'soluverde_school_calendar'


async def async_setup(hass, config):
    async def check(event):
        try:
            result = await hass.config_entries.flow.async_init(
                DOMAIN, context={"source": config_entries.SOURCE_USER}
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
            hass.async_create_task(hass.async_stop(1))
            raise
        hass.async_create_task(hass.async_stop())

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
        subprocess.run([sys.executable, "-m", "homeassistant", "-c", folder],
                       check=True, timeout=180)


if __name__ == "__main__":
    run()
