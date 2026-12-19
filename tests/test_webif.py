"""Tests for Weishaupt WebIF coordinator and entities."""

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest
from weishaupt_webif_api import WeishauptWebifError

from custom_components.weishaupt_modbus.const import CONF
from custom_components.weishaupt_modbus.webif.coordinator import (
    WeishauptWebifCoordinator,
)
from custom_components.weishaupt_modbus.webif.description.description import (
    WebifSensorDescription,
)
from custom_components.weishaupt_modbus.webif.description.params import (
    PARAMS_TEMPERATURE,
)
from custom_components.weishaupt_modbus.webif.entity import WebifSensor
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import UpdateFailed


def _make_webif_sensor(
    *,
    report_name: str,
    updated_categories: set[str],
    last_update_success: bool = True,
) -> WebifSensor:
    """Create a WebifSensor with a mocked coordinator."""
    coordinator = MagicMock()
    coordinator.last_update_success = last_update_success
    coordinator.updated_categories = updated_categories
    coordinator.api = MagicMock()

    entry = MagicMock()
    entry.data = {CONF.MAC: "AA:BB:CC:DD:EE:FF"}

    description = WebifSensorDescription(
        key="flow_temperature",
        report_name=report_name,
        params=PARAMS_TEMPERATURE,
    )
    return WebifSensor(coordinator, description, entry)


def test_webif_sensor_availability_tracks_category_and_coordinator() -> None:
    """Mark WebIF sensors unavailable until their category has been polled."""
    unpolled = _make_webif_sensor(
        report_name="heat_pump",
        updated_categories={"heating_circuit"},
    )
    assert unpolled.available is False

    polled = _make_webif_sensor(
        report_name="heat_pump",
        updated_categories={"heating_circuit", "heat_pump"},
    )
    assert polled.available is True

    failed = _make_webif_sensor(
        report_name="heat_pump",
        updated_categories={"heating_circuit", "heat_pump"},
        last_update_success=False,
    )
    assert failed.available is False


@pytest.mark.asyncio
async def test_webif_coordinator_tracks_updated_categories(
    hass: HomeAssistant,
) -> None:
    """Track category availability across round-robin polls and invalid payloads."""
    api = MagicMock()
    api.request_delay = 0.0
    api.update_all = AsyncMock(
        side_effect=[
            {"heating_circuit": {"flow_temperature": 32.5}},
            {"heat_pump": None},
        ]
    )

    entry = MagicMock()
    entry.data = {
        CONF.CB_WEBIF_HK1: True,
        CONF.CB_WEBIF_WP: True,
    }

    coordinator = WeishauptWebifCoordinator(
        hass=hass,
        api=api,
        entry=entry,
        mcu_lock=asyncio.Lock(),
    )

    await coordinator._async_update_data()
    assert coordinator.updated_categories == {"heating_circuit"}

    coordinator.updated_categories.add("heat_pump")
    await coordinator._async_update_data()
    assert coordinator.updated_categories == {"heating_circuit"}


@pytest.mark.asyncio
async def test_webif_coordinator_raises_update_failed_on_error(
    hass: HomeAssistant,
) -> None:
    """Convert WebIF client errors into UpdateFailed."""
    api = MagicMock()
    api.request_delay = 0.0
    api.update_all = AsyncMock(side_effect=WeishauptWebifError("connection failed"))

    entry = MagicMock()
    entry.data = {CONF.CB_WEBIF_WP: True}

    coordinator = WeishauptWebifCoordinator(
        hass=hass,
        api=api,
        entry=entry,
        mcu_lock=asyncio.Lock(),
    )

    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()
