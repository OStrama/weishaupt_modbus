"""Tests for the Weishaupt coordinator."""

import asyncio
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from modbus_connection.exceptions import ModbusError
from modbus_connection.model import UpdateReport
import pytest

from custom_components.weishaupt_modbus.const import CONST
from custom_components.weishaupt_modbus.modbus.coordinator import (
    WeishauptCoordinator,
    scan_interval,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import UpdateFailed


@pytest.mark.asyncio
async def test_partial_update_failure_is_logged(hass: HomeAssistant, caplog):
    """Test that failed reports are logged."""
    device = MagicMock()

    error = RuntimeError("test failure")
    device.async_update = AsyncMock(
        return_value=UpdateReport(
            updated={"system"},
            failed={"heat_pump": error},
        )
    )

    coordinator = WeishauptCoordinator(
        hass=hass,
        device=device,
        mcu_lock=asyncio.Lock(),
    )

    await coordinator._async_update_data()

    assert "Failed to update Weishaupt reports: heat_pump: test failure" in caplog.text


@pytest.mark.asyncio
async def test_modbus_error_raises_update_failed(hass: HomeAssistant) -> None:
    """Test that a ModbusError is converted into UpdateFailed."""
    device = MagicMock()
    device.async_update = AsyncMock(side_effect=ModbusError("bus error"))
    coordinator = WeishauptCoordinator(
        hass=hass, device=device, mcu_lock=asyncio.Lock()
    )

    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()


@pytest.mark.asyncio
async def test_all_reports_failed_raises_update_failed(
    hass: HomeAssistant,
) -> None:
    """Test that failing every subsystem raises UpdateFailed."""
    device = MagicMock()
    device.async_update = AsyncMock(
        return_value=UpdateReport(
            updated=set(),
            failed={"system": ModbusError("timeout")},
        )
    )
    coordinator = WeishauptCoordinator(
        hass=hass, device=device, mcu_lock=asyncio.Lock()
    )

    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()


@pytest.mark.asyncio
async def test_recovered_report_is_logged(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """Test that recovering a previously failed subsystem is logged."""
    device = MagicMock()
    device.async_update = AsyncMock(
        side_effect=[
            UpdateReport(
                updated={"system_input"},
                failed={"heat_pump_input": ModbusError("glitch")},
            ),
            UpdateReport(
                updated={"system_input", "heat_pump_input"},
                failed={},
            ),
        ]
    )
    coordinator = WeishauptCoordinator(
        hass=hass, device=device, mcu_lock=asyncio.Lock()
    )

    with caplog.at_level("INFO"):
        await coordinator._async_update_data()
        await coordinator._async_update_data()

    assert "Recovered Weishaupt reports: heat_pump_input" in caplog.text


def test_scan_interval_defaults_and_options() -> None:
    """Return the configured option interval or the default."""
    assert scan_interval(SimpleNamespace(options={})) == CONST.SCAN_INTERVAL
    assert scan_interval(
        SimpleNamespace(options={CONST.OPTION_SCAN_INTERVAL: 45})
    ) == timedelta(seconds=45)
