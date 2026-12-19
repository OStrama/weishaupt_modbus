"""Tests for the heating circuit feed temperature fallback."""

from types import SimpleNamespace
from typing import cast

import pytest

from custom_components.weishaupt_modbus.modbus.descriptions.description import (
    SensorDescription,
)
from custom_components.weishaupt_modbus.modbus.descriptions.heating_circuit import (
    HEATING_CIRCUIT_ENTITIES,
    HEATING_CIRCUIT_ENTITIES2,
)
from custom_components.weishaupt_modbus.modbus.weishaupt_modbus_client.model.device import (
    Weishaupt,
)
from custom_components.weishaupt_modbus.modbus.weishaupt_modbus_client.model.enums import (
    HeatingCircuitConfiguration,
    HeatPumpOperation,
)


def _flow_sensor(entities: tuple) -> SensorDescription:
    """Return the flow_temperature SensorDescription from a circuit tuple."""
    return next(
        entity
        for entity in entities
        if isinstance(entity, SensorDescription) and entity.key == "flow_temperature"
    )


def _make_device(
    *,
    circuit_flow: float | None,
    configuration: HeatingCircuitConfiguration | None,
    operation: HeatPumpOperation | None,
    hp_flow: float | None = 38.5,
    circuit_index: int = 0,
) -> Weishaupt:
    """Build a minimal fake device for feed temperature tests."""
    inputs = [SimpleNamespace(flow_temperature=99.0) for _ in range(5)]
    configs = [
        SimpleNamespace(configuration=HeatingCircuitConfiguration.OFF) for _ in range(5)
    ]
    inputs[circuit_index] = SimpleNamespace(flow_temperature=circuit_flow)
    configs[circuit_index] = SimpleNamespace(configuration=configuration)
    return cast(
        Weishaupt,
        SimpleNamespace(
            heating_circuit_inputs=inputs,
            heating_circuit_configs=configs,
            heat_pump_input=SimpleNamespace(
                operation=operation,
                flow_temperature=hp_flow,
            ),
        ),
    )


def test_real_sensor_is_never_overridden() -> None:
    """Keep the dedicated circuit sensor value even during DHW mode."""
    sensor = _flow_sensor(HEATING_CIRCUIT_ENTITIES2)
    device = _make_device(
        circuit_flow=29.5,
        configuration=HeatingCircuitConfiguration.MIXING_CIRCUIT,
        operation=HeatPumpOperation.HOT_WATER,
        hp_flow=52.0,
        circuit_index=1,
    )
    assert sensor.value_fn(device) == 29.5


@pytest.mark.parametrize(
    "configuration",
    [
        HeatingCircuitConfiguration.PUMP_CIRCUIT,
        HeatingCircuitConfiguration.PUMP_SETPOINT,
    ],
)
@pytest.mark.parametrize(
    "operation",
    [
        HeatPumpOperation.MANUAL_HEATING,
        HeatPumpOperation.MANUAL_COOLING,
        HeatPumpOperation.ELEVATED_OPERATION,
        HeatPumpOperation.FROST_PROTECTION,
        HeatPumpOperation.HEATING,
        HeatPumpOperation.COOLING,
        HeatPumpOperation.PASSIVE_COOLING,
        HeatPumpOperation.SCREED_PROGRAM,
        HeatPumpOperation.LOWERING,
        HeatPumpOperation.HEATING_SGR,
    ],
)
def test_direct_circuit_uses_hp_feed_in_heating_or_cooling_modes(
    configuration: HeatingCircuitConfiguration,
    operation: HeatPumpOperation,
) -> None:
    """Use heat pump feed temperature when a direct circuit lacks its own sensor."""
    sensor = _flow_sensor(HEATING_CIRCUIT_ENTITIES)
    device = _make_device(
        circuit_flow=None,
        configuration=configuration,
        operation=operation,
        hp_flow=34.2,
    )
    assert sensor.value_fn(device) == 34.2


@pytest.mark.parametrize(
    "operation",
    [
        None,
        HeatPumpOperation.HOT_WATER,
        HeatPumpOperation.HOT_WATER_SGR,
        HeatPumpOperation.LEGIONELLA_PROTECTION,
        HeatPumpOperation.DEFROST,
        HeatPumpOperation.STANDBY,
        HeatPumpOperation.SUMMER,
    ],
)
def test_direct_circuit_hides_hp_feed_outside_heating_or_cooling(
    operation: HeatPumpOperation | None,
) -> None:
    """Return None during DHW/defrost/idle so DHW spikes are not shown on HC1."""
    sensor = _flow_sensor(HEATING_CIRCUIT_ENTITIES)
    device = _make_device(
        circuit_flow=None,
        configuration=HeatingCircuitConfiguration.PUMP_CIRCUIT,
        operation=operation,
        hp_flow=52.0,
    )
    assert sensor.value_fn(device) is None


@pytest.mark.parametrize(
    "configuration",
    [
        None,
        HeatingCircuitConfiguration.OFF,
        HeatingCircuitConfiguration.MIXING_CIRCUIT,
    ],
)
def test_non_direct_circuit_does_not_fallback(
    configuration: HeatingCircuitConfiguration | None,
) -> None:
    """Do not copy the heat pump feed into OFF or mixed circuits."""
    sensor = _flow_sensor(HEATING_CIRCUIT_ENTITIES)
    device = _make_device(
        circuit_flow=None,
        configuration=configuration,
        operation=HeatPumpOperation.HEATING,
        hp_flow=38.5,
    )
    assert sensor.value_fn(device) is None
