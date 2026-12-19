"""Tests for the Weishaupt system error codes."""

import pytest

from custom_components.weishaupt_modbus.modbus.weishaupt_modbus_client.model.enums import (
    SysError,
)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (65535, SysError.NO_ERROR),
        (1, SysError.REFRIGERANT_SENSOR_EXPANSION_INLET),
        (13, SysError.INVERTER_COMMUNICATION),
        (30, SysError.HIGH_EVAPORATION_TEMPERATURE),
        (40, SysError.LOW_FLOW),
        (50, SysError.OUTDOOR_SENSOR_INTERRUPTED),
        (90, SysError.ANALOG_INPUT_AE1_INTERRUPTED),
        (101, SysError.OUTSIDE_OPERATING_LIMITS),
        (123, SysError.MODBUS_CONNECTION),
        (150, SysError.COMPRESSOR_CURRENT_SENSOR_PHASE_U),
        (184, SysError.VOLTAGE_HIGH),
    ],
)
def test_system_error_values(value: int, expected: SysError) -> None:
    """Test conversion of raw system error values."""
    assert SysError(value) is expected


def test_no_error_value() -> None:
    """Test the special no-error value."""
    assert SysError.NO_ERROR.value == 65535


def test_system_error_is_int_enum() -> None:
    """Test that system errors behave like integer values."""
    assert isinstance(SysError.NO_ERROR, int)
    assert SysError.INVERTER_COMMUNICATION == 13  # type: ignore[comparison-overlap]


def test_unknown_system_error_raises() -> None:
    """Test that an unknown error code is rejected."""
    with pytest.raises(ValueError):
        SysError(9999)
