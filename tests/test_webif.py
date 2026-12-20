"""Tests for Weishaupt WebIF coordinator and entities."""

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest
from weishaupt_webif_api import WeishauptWebifError

from custom_components.weishaupt_modbus.const import CONF, CONST
from custom_components.weishaupt_modbus.webif.coordinator import (
    WeishauptWebifCoordinator,
)
from custom_components.weishaupt_modbus.webif.description.all import get_webif_entities
from custom_components.weishaupt_modbus.webif.description.description import (
    WebifSensorDescription,
)
from custom_components.weishaupt_modbus.webif.description.heating_circuits import (
    WEBIF_HEATING_CIRCUIT,
    WEBIF_HEATING_CIRCUIT2,
    WEBIF_HEATING_CIRCUIT3,
    WEBIF_HEATING_CIRCUIT4,
    WEBIF_HEATING_CIRCUIT5,
)
from custom_components.weishaupt_modbus.webif.description.params import (
    PARAMS_TEMPERATURE,
    SensorParams,
)
from custom_components.weishaupt_modbus.webif.description.secondary_heat_source import (
    WEBIF_SECONDARY_HEAT_SOURCE,
)
from custom_components.weishaupt_modbus.webif.description.statistics import (
    WEBIF_STATISTICS,
)
from custom_components.weishaupt_modbus.webif.description.waermepumpe import (
    WEBIF_HEAT_PUMP,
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


@pytest.mark.asyncio
async def test_webif_coordinator_no_categories_mock_and_timeout(
    hass: HomeAssistant,
) -> None:
    """Handle empty category selection, mock mode, and timeouts."""
    api = MagicMock()
    api.request_delay = 0.0
    api.update_all = AsyncMock(side_effect=TimeoutError("timed out"))
    api.update_all_mock = AsyncMock(
        return_value={"heat_pump": {"flow_temperature": 31.0}}
    )

    empty_entry = MagicMock()
    empty_entry.data = {}
    empty_coordinator = WeishauptWebifCoordinator(
        hass=hass,
        api=api,
        entry=empty_entry,
        mcu_lock=asyncio.Lock(),
    )
    assert await empty_coordinator._async_update_data() == {}
    api.update_all.assert_not_awaited()

    mock_entry = MagicMock()
    mock_entry.data = {
        CONF.CB_WEBIF_WP: True,
        CONF.CB_WEBIF_MOCKUP_DATA: True,
    }
    mock_coordinator = WeishauptWebifCoordinator(
        hass=hass,
        api=api,
        entry=mock_entry,
        mcu_lock=asyncio.Lock(),
    )
    result = await mock_coordinator._async_update_data()
    assert result == {"flow_temperature": 31.0}
    api.update_all_mock.assert_awaited_once_with(["heat_pump"])

    timeout_entry = MagicMock()
    timeout_entry.data = {CONF.CB_WEBIF_WP: True}
    timeout_coordinator = WeishauptWebifCoordinator(
        hass=hass,
        api=api,
        entry=timeout_entry,
        mcu_lock=asyncio.Lock(),
    )
    with pytest.raises(UpdateFailed):
        await timeout_coordinator._async_update_data()


def test_webif_categories_and_entities_for_all_options(hass: HomeAssistant) -> None:
    """Selecting every WebIF checkbox enables all categories and entity descriptions."""
    empty_entry = MagicMock()
    empty_entry.data = {}
    assert get_webif_entities(empty_entry) == []

    all_entry = MagicMock()
    all_entry.data = {
        CONF.CB_WEBIF_HK1: True,
        CONF.CB_WEBIF_HK2: True,
        CONF.CB_WEBIF_HK3: True,
        CONF.CB_WEBIF_HK4: True,
        CONF.CB_WEBIF_HK5: True,
        CONF.CB_WEBIF_WP: True,
        CONF.CB_WEBIF_2WEZ: True,
        CONF.CB_WEBIF_SATISTICS: True,
    }

    coordinator = WeishauptWebifCoordinator(
        hass=hass,
        api=MagicMock(),
        entry=all_entry,
        mcu_lock=asyncio.Lock(),
    )
    assert coordinator._get_categories() == [
        "heating_circuit",
        "heating_circuit2",
        "heating_circuit3",
        "heating_circuit4",
        "heating_circuit5",
        "heat_pump",
        "electric_heater",
        "statistics",
    ]
    assert get_webif_entities(all_entry) == [
        *WEBIF_HEATING_CIRCUIT,
        *WEBIF_HEATING_CIRCUIT2,
        *WEBIF_HEATING_CIRCUIT3,
        *WEBIF_HEATING_CIRCUIT4,
        *WEBIF_HEATING_CIRCUIT5,
        *WEBIF_HEAT_PUMP,
        *WEBIF_SECONDARY_HEAT_SOURCE,
        *WEBIF_STATISTICS,
    ]


def test_webif_sensor_native_value_and_device_info() -> None:
    """Format scalar, enum, and missing values and expose WebIF DeviceInfo."""
    coordinator = MagicMock()
    coordinator.last_update_success = True
    coordinator.updated_categories = {"heat_pump"}
    coordinator.api = MagicMock()

    entry = MagicMock()
    entry.data = {
        CONF.MAC: "AA:BB:CC:DD:EE:FF",
        CONF.MODEL: "WBB 12",
        CONF.FIRMWARE: "V5.2",
    }

    scalar_desc = WebifSensorDescription(
        key="flow_temperature",
        report_name="heat_pump",
        params=PARAMS_TEMPERATURE,
    )
    coordinator.api.get_value.return_value = None
    assert WebifSensor(coordinator, scalar_desc, entry).native_value is None

    coordinator.api.get_value.return_value = "32.5"
    scalar_sensor = WebifSensor(coordinator, scalar_desc, entry)
    assert scalar_sensor.native_value == "32.5"

    enum_desc = WebifSensorDescription(
        key="mode",
        report_name="heat_pump",
        params=SensorParams(is_enum=True),
    )
    enum_sensor = WebifSensor(coordinator, enum_desc, entry)
    coordinator.api.get_value.return_value = "heating"
    assert enum_sensor.native_value == "heat_pump_mode_heating"

    info = scalar_sensor.device_info
    assert info["identifiers"] == {(CONST.DOMAIN, "AA:BB:CC:DD:EE:FF_webif_heat_pump")}
    assert info["translation_key"] == "dev_webif_heat_pump"
    assert info["manufacturer"] == "Weishaupt"
    assert info["model"] == "WBB 12"
    assert info["sw_version"] == "V5.2"
