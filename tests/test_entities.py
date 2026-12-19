"""Tests for Weishaupt entities."""

from enum import Enum, IntEnum
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock

from modbus_connection.exceptions import ModbusError
import pytest

from custom_components.weishaupt_modbus.const import CONF, CONST
from custom_components.weishaupt_modbus.modbus.descriptions.calculated import (
    calculate_thermal_power,
    round_cop,
)
from custom_components.weishaupt_modbus.modbus.descriptions.description import (
    NumberDescription,
    SelectDescription,
    SensorDescription,
)
from custom_components.weishaupt_modbus.modbus.descriptions.params import (
    EMPTY,
    ENUM,
    NUMBER_EMPTY,
    NumberParams,
)
from custom_components.weishaupt_modbus.modbus.descriptions.second_heat_source import (
    SECOND_HEAT_SOURCE_ENTITIES,
)
from custom_components.weishaupt_modbus.modbus.entities import (
    WeishauptNumber,
    WeishauptSelect,
    WeishauptSensor,
)
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError


def create_entity(
    updated: set[str], coordinator_available: bool = True
) -> WeishauptSensor:
    """Create a Weishaupt sensor with mocked coordinator data."""
    coordinator = MagicMock()
    coordinator.data.updated = updated
    coordinator.device = MagicMock()

    # CoordinatorEntity.available reads coordinator.last_update_success.
    coordinator.last_update_success = coordinator_available

    config_entry = MagicMock()
    config_entry.data = {
        CONF.MAC: "AA:BB:CC:DD:EE:FF",
    }

    description = SECOND_HEAT_SOURCE_ENTITIES[0]
    assert isinstance(description, SensorDescription)

    return WeishauptSensor(
        coordinator,
        description,
        config_entry,
    )


def test_entity_available_when_report_was_updated() -> None:
    """Test that an entity is available when its report was updated."""
    entity = create_entity({"second_heat_source_input"})

    assert entity.available is True


def test_entity_unavailable_when_report_was_not_updated() -> None:
    """Test that an entity is unavailable when its report was not updated."""
    entity = create_entity({"system"})

    assert entity.available is False


def test_entity_unavailable_when_coordinator_update_failed() -> None:
    """Test that an entity is unavailable when the coordinator update failed."""
    entity = create_entity(
        {"second_heat_source_input"},
        coordinator_available=False,
    )

    assert entity.available is False


def test_entity_device_info() -> None:
    """Test device information."""
    entity = create_entity({"second_heat_source_input"})

    device_info = entity.device_info

    assert device_info.identifiers == {
        (CONST.DOMAIN, "AA:BB:CC:DD:EE:FF_second_heat_source")
    }
    assert device_info.translation_key == "dev_second_heat_source"
    assert device_info.sw_version is None
    assert device_info.model is None
    assert device_info.manufacturer == "Weishaupt"


def create_sensor_entity(
    value: Any,
    *,
    is_enum: bool = False,
    calculated_value_fn: Any = None,
) -> WeishauptSensor:
    """Create a sensor with a controlled value function."""
    coordinator = MagicMock()
    coordinator.device = MagicMock()

    config_entry = MagicMock()
    config_entry.data = {
        CONF.MAC: "AA:BB:CC:DD:EE:FF",
    }
    coordinator.config_entry = config_entry

    value_fn = MagicMock(return_value=value)

    description = SensorDescription(
        key="test_value",
        report_name="heat_pump",
        # The entity uses params.is_enum to decide whether to format the value.
        params=ENUM if is_enum else EMPTY,
        value_fn=value_fn,
        calculated_value_fn=calculated_value_fn,
    )

    return WeishauptSensor(coordinator, description, config_entry)


def test_sensor_native_value() -> None:
    """Test a normal sensor value."""
    entity = create_sensor_entity(12.5)

    assert entity.native_value == 12.5
    cast(MagicMock, entity.description.value_fn).assert_called_once_with(
        entity.coordinator.device
    )


def test_sensor_native_value_none() -> None:
    """Test a sensor without a value."""
    entity = create_sensor_entity(None)

    assert entity.native_value is None
    cast(MagicMock, entity.description.value_fn).assert_called_once_with(
        entity.coordinator.device
    )


def test_sensor_native_value_enum() -> None:
    """Test an enum sensor value."""
    entity = create_sensor_entity(3, is_enum=True)

    assert entity.native_value == "heat_pump_test_value_3"
    cast(MagicMock, entity.description.value_fn).assert_called_once_with(
        entity.coordinator.device
    )


def test_sensor_native_value_calculated_missing_powermap() -> None:
    """Return None when powermap has not been initialized yet."""
    calculated_value_fn = MagicMock(return_value=42.5)
    entity = create_sensor_entity(12.5, calculated_value_fn=calculated_value_fn)
    cast(Any, entity._weishaupt_config_entry.runtime_data).powermap = None

    assert entity.native_value is None
    calculated_value_fn.assert_not_called()


def test_sensor_native_value_calculated() -> None:
    """Test a calculated sensor value."""
    calculated_value_fn = MagicMock(return_value=42.5)

    entity = create_sensor_entity(
        12.5,
        calculated_value_fn=calculated_value_fn,
    )

    assert entity.native_value == 42.5
    calculated_value_fn.assert_called_once_with(
        entity.coordinator,
        entity._weishaupt_config_entry.runtime_data.powermap,
    )


def create_calculated_sensor() -> WeishauptSensor:
    """Create a sensor using the real thermal power calculation."""
    coordinator = MagicMock()
    coordinator.device = MagicMock()

    config_entry = MagicMock()
    config_entry.data = {
        CONF.MAC: "AA:BB:CC:DD:EE:FF",
    }
    config_entry.runtime_data.powermap = MagicMock()
    coordinator.config_entry = config_entry

    description = SensorDescription(
        key="thermal_power",
        report_name="heat_pump",
        params=EMPTY,
        value_fn=MagicMock(return_value=None),
        calculated_value_fn=calculate_thermal_power,
    )

    return WeishauptSensor(
        coordinator,
        description,
        config_entry,
    )


def test_sensor_calculated_value_missing_power_request() -> None:
    """Test calculated value when power request is unavailable."""
    entity = create_calculated_sensor()
    assert entity.coordinator.config_entry is not None

    entity.coordinator.device.heat_pump_input.power_request = None
    entity.coordinator.device.system_input.intake_temperature = 10.0
    entity.coordinator.device.heat_pump_input.flow_temperature = 35.0

    assert entity.native_value is None
    entity.coordinator.config_entry.runtime_data.powermap.map.assert_not_called()


def test_sensor_calculated_value_missing_intake_temperature() -> None:
    """Test calculated value when intake temperature is unavailable."""
    entity = create_calculated_sensor()
    assert entity.coordinator.config_entry is not None

    entity.coordinator.device.heat_pump_input.power_request = 50
    entity.coordinator.device.system_input.intake_temperature = None
    entity.coordinator.device.heat_pump_input.flow_temperature = 35.0

    assert entity.native_value is None
    entity.coordinator.config_entry.runtime_data.powermap.map.assert_not_called()


def test_sensor_calculated_value_missing_flow_temperature() -> None:
    """Test calculated value when flow temperature is unavailable."""
    entity = create_calculated_sensor()
    assert entity.coordinator.config_entry is not None

    entity.coordinator.device.heat_pump_input.power_request = 50
    entity.coordinator.device.system_input.intake_temperature = 10.0
    entity.coordinator.device.heat_pump_input.flow_temperature = None

    assert entity.native_value is None
    entity.coordinator.config_entry.runtime_data.powermap.map.assert_not_called()


def test_sensor_calculated_value_no_power_map_result() -> None:
    """Test calculated value when the power map has no result."""
    entity = create_calculated_sensor()
    assert entity.coordinator.config_entry is not None

    entity.coordinator.device.heat_pump_input.power_request = 50
    entity.coordinator.device.system_input.intake_temperature = 10.0
    entity.coordinator.device.heat_pump_input.flow_temperature = 35.0
    entity.coordinator.config_entry.runtime_data.powermap.map.return_value = None

    assert entity.native_value is None

    entity.coordinator.config_entry.runtime_data.powermap.map.assert_called_once_with(
        100.0,
        350.0,
    )


def test_sensor_calculated_value() -> None:
    """Test calculated thermal power."""
    entity = create_calculated_sensor()
    assert entity.coordinator.config_entry is not None

    entity.coordinator.device.heat_pump_input.power_request = 50
    entity.coordinator.device.system_input.intake_temperature = 10.0
    entity.coordinator.device.heat_pump_input.flow_temperature = 35.0
    entity.coordinator.config_entry.runtime_data.powermap.map.return_value = 8.0

    assert entity.native_value == 4.0

    entity.coordinator.config_entry.runtime_data.powermap.map.assert_called_once_with(
        100.0,
        350.0,
    )


def create_number_entity(write_enabled: bool = True) -> WeishauptNumber:
    """Create a number with mocked callbacks."""
    coordinator = MagicMock()
    coordinator.device = MagicMock()
    coordinator.async_request_refresh = AsyncMock()

    config_entry = MagicMock()
    config_entry.data = {
        CONF.MAC: "AA:BB:CC:DD:EE:FF",
    }
    config_entry.runtime_data.write_enabled = write_enabled

    value_fn = MagicMock(return_value=20.5)
    set_value_fn = AsyncMock()

    description = NumberDescription(
        key="test_value",
        report_name="heat_pump",
        params=NUMBER_EMPTY,
        value_fn=value_fn,
        set_value_fn=set_value_fn,
    )

    return WeishauptNumber(coordinator, description, config_entry)


def test_number_native_value() -> None:
    """Test the current number value."""
    entity = create_number_entity()

    assert entity.native_value == 20.5
    cast(MagicMock, entity.description.value_fn).assert_called_once_with(
        entity.coordinator.device
    )


@pytest.mark.asyncio
async def test_number_set_native_value() -> None:
    """Test setting a number value."""
    entity = create_number_entity()

    await entity.async_set_native_value(23.5)

    cast(AsyncMock, entity.description.set_value_fn).assert_awaited_once_with(
        entity.coordinator.device,
        23.5,
    )
    cast(AsyncMock, entity.coordinator.async_request_refresh).assert_awaited_once()


@pytest.mark.asyncio
async def test_number_set_native_value_rejected_when_write_disabled() -> None:
    """Test that writes are rejected while the write-enable switch is off."""
    entity = create_number_entity(write_enabled=False)

    with pytest.raises(ServiceValidationError):
        await entity.async_set_native_value(23.5)

    cast(AsyncMock, entity.description.set_value_fn).assert_not_awaited()
    cast(AsyncMock, entity.coordinator.async_request_refresh).assert_not_awaited()


class SelectTestEnum(Enum):
    """Test select enum."""

    OFF = 0
    ON = 1
    AUTO = 2


def create_select_entity(
    value: int | None, write_enabled: bool = True
) -> WeishauptSelect:
    """Create a select with a controlled value."""
    coordinator = MagicMock()
    coordinator.device = MagicMock()
    coordinator.async_request_refresh = AsyncMock()

    config_entry = MagicMock()
    config_entry.data = {
        CONF.MAC: "AA:BB:CC:DD:EE:FF",
    }
    config_entry.runtime_data.write_enabled = write_enabled

    value_fn = MagicMock(return_value=value)
    set_value_fn = AsyncMock()

    description = SelectDescription(
        key="test_mode",
        report_name="heat_pump",
        options={member.value: member.name for member in SelectTestEnum},
        value_fn=value_fn,
        set_value_fn=set_value_fn,
    )

    return WeishauptSelect(coordinator, description, config_entry)


def test_select_options() -> None:
    """Test select options."""
    entity = create_select_entity(SelectTestEnum.ON.value)

    assert entity.options == ["OFF", "ON", "AUTO"]


def test_select_current_option() -> None:
    """Test the current select option."""
    entity = create_select_entity(SelectTestEnum.ON.value)

    assert entity.current_option == "ON"
    cast(MagicMock, entity.description.value_fn).assert_called_once_with(
        entity.coordinator.device
    )


def test_select_current_option_none() -> None:
    """Test a select without a value."""
    entity = create_select_entity(None)

    assert entity.current_option is None
    cast(MagicMock, entity.description.value_fn).assert_called_once_with(
        entity.coordinator.device
    )


@pytest.mark.asyncio
async def test_select_option() -> None:
    """Test setting a select option."""
    entity = create_select_entity(SelectTestEnum.OFF.value)

    await entity.async_select_option("AUTO")

    cast(AsyncMock, entity.description.set_value_fn).assert_awaited_once_with(
        entity.coordinator.device,
        SelectTestEnum.AUTO.value,
    )
    cast(AsyncMock, entity.coordinator.async_request_refresh).assert_awaited_once()


@pytest.mark.asyncio
async def test_select_option_rejected_when_write_disabled() -> None:
    """Test that select writes are rejected while the write-enable switch is off."""
    entity = create_select_entity(SelectTestEnum.OFF.value, write_enabled=False)

    with pytest.raises(ServiceValidationError):
        await entity.async_select_option("AUTO")

    cast(AsyncMock, entity.description.set_value_fn).assert_not_awaited()
    cast(AsyncMock, entity.coordinator.async_request_refresh).assert_not_awaited()


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, None),
        (3.0957, 3.1),
        (3.126, 3.13),
    ],
)
def test_round_cop(value: float | None, expected: float | None) -> None:
    """Test rounding COP values."""
    assert round_cop(value) == expected


class _DummyEnum(IntEnum):
    """Minimal enum for testing select option lookup."""

    OFF = 0
    ON = 1


def _make_mock_coordinator() -> MagicMock:
    """Build a minimal coordinator mock for entity unit tests."""
    coordinator = MagicMock()
    coordinator.device = MagicMock()
    coordinator.last_update_success = True
    return coordinator


def test_number_dynamic_min_max_values() -> None:
    """Test dynamic min/max bounds and fallback to static attributes."""
    coordinator = _make_mock_coordinator()
    entry = MagicMock()
    entry.entry_id = "test_entry"

    params = NumberParams(
        native_min_value=10.0,
        native_max_value=50.0,
        native_step=0.5,
    )

    # Case 1: min_value_fn and max_value_fn return dynamic values
    desc_dynamic = NumberDescription(
        key="test_dynamic_num",
        report_name="Test Dynamic Number",
        params=params,
        value_fn=lambda _dev: 20.0,
        set_value_fn=AsyncMock(),
        min_value_fn=lambda _dev: 18.5,
        max_value_fn=lambda _dev: 42.0,
    )
    entity_dynamic = WeishauptNumber(coordinator, desc_dynamic, entry)
    assert entity_dynamic.native_min_value == 18.5
    assert entity_dynamic.native_max_value == 42.0

    # Case 2: min_value_fn and max_value_fn are defined but return None -> fallback
    desc_fallback = NumberDescription(
        key="test_fallback_num",
        report_name="Test Fallback Number",
        params=params,
        value_fn=lambda _dev: 20.0,
        set_value_fn=AsyncMock(),
        min_value_fn=lambda _dev: None,
        max_value_fn=lambda _dev: None,
    )
    entity_fallback = WeishauptNumber(coordinator, desc_fallback, entry)
    assert entity_fallback.native_min_value == 10.0
    assert entity_fallback.native_max_value == 50.0


def test_select_current_option_unknown_enum_value() -> None:
    """Test select returns None when device reports an invalid enum value."""
    coordinator = _make_mock_coordinator()
    entry = MagicMock()
    entry.entry_id = "test_entry"

    desc = SelectDescription(
        key="test_select",
        report_name="Test Select",
        options={member.value: member.name for member in _DummyEnum},
        value_fn=lambda _dev: 999,
        set_value_fn=AsyncMock(),
    )
    entity = WeishauptSelect(coordinator, desc, entry)

    assert entity.current_option is None


@pytest.mark.asyncio
async def test_number_set_native_value_write_error() -> None:
    """Test that Modbus write failures raise translated HomeAssistantError."""
    entity = create_number_entity()
    cast(AsyncMock, entity.description.set_value_fn).side_effect = ModbusError(
        "write failed"
    )

    with pytest.raises(HomeAssistantError) as exc_info:
        await entity.async_set_native_value(23.5)

    assert exc_info.value.translation_domain == CONST.DOMAIN
    assert exc_info.value.translation_key == "write_failed"
    cast(AsyncMock, entity.coordinator.async_request_refresh).assert_not_awaited()


@pytest.mark.asyncio
async def test_select_option_write_error() -> None:
    """Test that select Modbus write failures raise translated HomeAssistantError."""
    entity = create_select_entity(SelectTestEnum.OFF.value)
    cast(AsyncMock, entity.description.set_value_fn).side_effect = ModbusError(
        "write failed"
    )

    with pytest.raises(HomeAssistantError) as exc_info:
        await entity.async_select_option("AUTO")

    assert exc_info.value.translation_domain == CONST.DOMAIN
    assert exc_info.value.translation_key == "write_failed"
    cast(AsyncMock, entity.coordinator.async_request_refresh).assert_not_awaited()


def test_enum_sensor_device_class_options_and_metadata() -> None:
    """Test SensorDeviceClass.ENUM, options, and entity category/default flags."""
    coordinator = _make_mock_coordinator()
    entry = MagicMock()
    entry.data = {CONF.MAC: "AA:BB:CC:DD:EE:FF"}
    coordinator.config_entry = entry

    desc = SensorDescription(
        key="mode",
        report_name="heat_pump",
        params=ENUM,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        options=_DummyEnum,
        value_fn=lambda _dev: _DummyEnum.ON,
    )
    entity = WeishauptSensor(coordinator, desc, entry)

    assert entity.device_class is SensorDeviceClass.ENUM
    assert entity.options == ["heat_pump_mode_0", "heat_pump_mode_1"]
    assert entity.entity_category is EntityCategory.DIAGNOSTIC
    assert entity.entity_registry_enabled_default is False
    assert entity.native_value == "heat_pump_mode_1"

    desc_unknown = SensorDescription(
        key="mode",
        report_name="heat_pump",
        params=ENUM,
        options=_DummyEnum,
        value_fn=lambda _dev: 99,
    )
    assert WeishauptSensor(coordinator, desc_unknown, entry).native_value is None
