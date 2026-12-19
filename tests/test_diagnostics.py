"""Tests for Weishaupt Modbus diagnostics."""

from types import SimpleNamespace
from unittest.mock import MagicMock

from custom_components.weishaupt_modbus.const import CONF, CONST
from custom_components.weishaupt_modbus.diagnostics import (
    async_get_config_entry_diagnostics,
)
from homeassistant.core import HomeAssistant


async def test_async_get_config_entry_diagnostics(
    hass: HomeAssistant,
) -> None:
    """Test diagnostics output and sensitive data redaction."""
    entry = MagicMock()
    entry.data = {
        CONF.HOST: "192.168.1.225",
        CONF.MAC: "AA:BB:CC:DD:EE:FF",
        CONF.PASSWORD: "secret-password",
        CONF.USERNAME: "admin",
        CONF.WEBIF_TOKEN: "secret-token",
        "other_setting": "visible",
    }
    entry.options = {CONST.OPTION_SCAN_INTERVAL: 30}

    entry.runtime_data = SimpleNamespace(
        weishaupt_coordinator=SimpleNamespace(
            last_update_success=True,
            data=SimpleNamespace(
                updated={"system", "heat_pump"},
                failed={"heating": RuntimeError("connection lost")},
            ),
        ),
        write_enabled=True,
        webif_api=object(),
        webif_coordinator=object(),
    )

    result = await async_get_config_entry_diagnostics(hass, entry)

    assert result == {
        "config_entry": {
            CONF.HOST: "**REDACTED**",
            CONF.MAC: "**REDACTED**",
            CONF.PASSWORD: "**REDACTED**",
            CONF.USERNAME: "**REDACTED**",
            CONF.WEBIF_TOKEN: "**REDACTED**",
            "other_setting": "visible",
        },
        "options": {CONST.OPTION_SCAN_INTERVAL: 30},
        "coordinator": {
            "last_update_success": True,
            "data": {
                "updated": ["heat_pump", "system"],
                "failed": {"heating": "connection lost"},
            },
        },
        "profile": {
            "pump_layout": "STANDARD",
            "kennfeld_file": None,
        },
        "write_enabled": True,
        "webif": {
            "enabled": True,
            "coordinator_available": True,
        },
    }


async def test_async_get_config_entry_diagnostics_webif_disabled(
    hass: HomeAssistant,
) -> None:
    """Test diagnostics when WebIF is disabled."""
    entry = MagicMock()
    entry.data = {}
    entry.options = {}
    entry.runtime_data = SimpleNamespace(
        weishaupt_coordinator=SimpleNamespace(
            last_update_success=False,
            data=SimpleNamespace(updated=set(), failed={}),
        ),
        write_enabled=False,
        webif_api=None,
        webif_coordinator=None,
    )

    result = await async_get_config_entry_diagnostics(hass, entry)

    assert result["options"] == {}
    assert result["webif"] == {
        "enabled": False,
        "coordinator_available": False,
    }
    assert result["coordinator"] == {
        "last_update_success": False,
        "data": {"updated": [], "failed": {}},
    }
