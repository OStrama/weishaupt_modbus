"""Weishaupt heating circuit entity descriptions."""

from custom_components.weishaupt_modbus.modbus.weishaupt_modbus_client.model.device import (
    Weishaupt,
)
from custom_components.weishaupt_modbus.modbus.weishaupt_modbus_client.model.enums import (
    HeatingCircuitConfiguration,
    HeatingCircuitDemand,
    HeatingCircuitOperation,
    HeatPumpOperation,
)
from homeassistant.const import EntityCategory

from .description import (
    EntityDescription,
    NumberDescription,
    SelectDescription,
    SensorDescription,
)
from .params import (
    CONST_TEMP_COOLING,
    CONST_TEMP_HEATING,
    EMPTY,
    HEATING_CURVE,
    HUMIDITY,
    ROOM_TEMP_COMFORT,
    ROOM_TEMP_LOW,
    ROOM_TEMP_NORMAL,
    SUMMER_WINTER_SWITCH_TEMPERATURE,
    TEMPERATURE,
)

_DIRECT_CIRCUIT_CONFIGS = frozenset(
    {
        HeatingCircuitConfiguration.PUMP_CIRCUIT,
        HeatingCircuitConfiguration.PUMP_SETPOINT,
    }
)

_FEED_TEMP_FALLBACK_OPERATIONS = frozenset(
    {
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
    }
)


def _flow_temperature_value(device: Weishaupt, circuit: int) -> float | None:
    """Return circuit flow temperature, or heat pump feed on unmixed circuits."""
    circuit_flow = device.heating_circuit_inputs[circuit].flow_temperature
    if circuit_flow is not None:
        return circuit_flow
    configuration = device.heating_circuit_configs[circuit].configuration
    if configuration not in _DIRECT_CIRCUIT_CONFIGS:
        return None
    operation = device.heat_pump_input.operation
    if operation is None or operation not in _FEED_TEMP_FALLBACK_OPERATIONS:
        return None
    return device.heat_pump_input.flow_temperature


def _half_hour_label(half_hours: int) -> str:
    hours, half = divmod(half_hours, 2)
    return f"{hours}_5" if half else str(hours)


WATER_CONFIGURATION_OPTIONS: dict[int, str] = {
    HeatingCircuitConfiguration.OFF: "heating_circuit_water_configuration_off",
    HeatingCircuitConfiguration.PUMP_CIRCUIT: (
        "heating_circuit_water_configuration_pump"
    ),
    HeatingCircuitConfiguration.MIXING_CIRCUIT: (
        "heating_circuit_water_configuration_diverter_valve"
    ),
    HeatingCircuitConfiguration.PUMP_SETPOINT: (
        "heating_circuit_water_configuration_setpoint_pump_m1"
    ),
}

DEMAND_OPTIONS: dict[int, str] = {
    HeatingCircuitDemand.OFF: "heating_circuit_demand_off",
    HeatingCircuitDemand.WEATHER_CONTROLLED: (
        "heating_circuit_demand_weather_compensated"
    ),
    HeatingCircuitDemand.ROOM_CONTROLLED: "heating_circuit_demand_room_control",
    HeatingCircuitDemand.CONSTANT: "heating_circuit_demand_constant",
}

OPERATION_MODE_OPTIONS: dict[int, str] = {
    HeatingCircuitOperation.AUTOMATIC: "heating_circuit_operation_mode_automatic",
    HeatingCircuitOperation.COMFORT: "heating_circuit_operation_mode_comfort",
    HeatingCircuitOperation.NORMAL: "heating_circuit_operation_mode_normal",
    HeatingCircuitOperation.LOWERING: "heating_circuit_operation_mode_lowering",
    HeatingCircuitOperation.STANDBY: "heating_circuit_operation_mode_standby",
}

PARTY_PAUSE_OPTIONS: dict[int, str] = {
    **{i: f"heating_circuit_pause_{_half_hour_label(25 - i)}" for i in range(1, 25)},
    25: "heating_circuit_party_pause_automatic",
    **{i: f"heating_circuit_party_{_half_hour_label(i - 25)}" for i in range(26, 50)},
}


def _heating_circuit_entities(
    circuit: int,
    report_name: str,
) -> tuple[EntityDescription, ...]:
    """Return entity descriptions for a heating circuit."""

    return (
        SensorDescription(
            key="room_target_temperature",
            params=TEMPERATURE,
            report_name=report_name,
            value_fn=lambda device: (
                device.heating_circuit_inputs[circuit].room_target_temperature
            ),
        ),
        SensorDescription(
            key="room_temperature",
            params=TEMPERATURE,
            report_name=report_name,
            value_fn=lambda device: (
                device.heating_circuit_inputs[circuit].room_temperature
            ),
        ),
        SensorDescription(
            key="room_humidity",
            params=HUMIDITY,
            report_name=report_name,
            value_fn=lambda device: (
                device.heating_circuit_inputs[circuit].room_humidity
            ),
        ),
        SensorDescription(
            key="flow_target_temperature",
            params=TEMPERATURE,
            report_name=report_name,
            value_fn=lambda device: (
                device.heating_circuit_inputs[circuit].flow_target_temperature
            ),
        ),
        SensorDescription(
            key="flow_temperature",
            params=TEMPERATURE,
            report_name=report_name,
            value_fn=lambda device: _flow_temperature_value(device, circuit),
        ),
        SensorDescription(
            key="adr31106",
            params=EMPTY,
            report_name=report_name,
            entity_category=EntityCategory.DIAGNOSTIC,
            entity_registry_enabled_default=False,
            value_fn=lambda device: (
                device.heating_circuit_inputs[circuit].register_31106
            ),
        ),
        SelectDescription(
            key="water_configuration",
            options=WATER_CONFIGURATION_OPTIONS,
            report_name=report_name,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
            value_fn=lambda device: (
                device.heating_circuit_configs[circuit].configuration
            ),
            set_value_fn=lambda device, value: device.heating_circuit_configs[
                circuit
            ].write(
                "configuration",
                value,
            ),
        ),
        SelectDescription(
            key="demand",
            options=DEMAND_OPTIONS,
            report_name=report_name,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
            value_fn=lambda device: device.heating_circuit_configs[circuit].demand,
            set_value_fn=lambda device, value: device.heating_circuit_configs[
                circuit
            ].write(
                "demand",
                value,
            ),
        ),
        SelectDescription(
            key="operation_mode",
            options=OPERATION_MODE_OPTIONS,
            report_name=report_name,
            value_fn=lambda device: (
                device.heating_circuit_configs[circuit].operation_mode
            ),
            set_value_fn=lambda device, value: device.heating_circuit_configs[
                circuit
            ].write(
                "operation_mode",
                value,
            ),
        ),
        SelectDescription(
            key="party_pause",
            options=PARTY_PAUSE_OPTIONS,
            report_name=report_name,
            value_fn=lambda device: device.heating_circuit_configs[circuit].party_pause,
            set_value_fn=lambda device, value: device.heating_circuit_configs[
                circuit
            ].write(
                "party_pause",
                value,
            ),
        ),
        NumberDescription(
            key="comfort_room_target_temperature",
            params=ROOM_TEMP_COMFORT,
            report_name=report_name,
            value_fn=lambda device: (
                device.heating_circuit_configs[circuit].comfort_room_target_temperature
            ),
            min_value_fn=lambda device: (
                device.heating_circuit_configs[circuit].normal_room_target_temperature
            ),
            set_value_fn=lambda device, value: device.heating_circuit_configs[
                circuit
            ].write(
                "comfort_room_target_temperature",
                value,
            ),
        ),
        NumberDescription(
            key="normal_room_target_temperature",
            params=ROOM_TEMP_NORMAL,
            report_name=report_name,
            value_fn=lambda device: (
                device.heating_circuit_configs[circuit].normal_room_target_temperature
            ),
            min_value_fn=lambda device: (
                device.heating_circuit_configs[circuit].lowering_room_target_temperature
            ),
            max_value_fn=lambda device: (
                device.heating_circuit_configs[circuit].comfort_room_target_temperature
            ),
            set_value_fn=lambda device, value: device.heating_circuit_configs[
                circuit
            ].write(
                "normal_room_target_temperature",
                value,
            ),
        ),
        NumberDescription(
            key="lowering_room_target_temperature",
            params=ROOM_TEMP_LOW,
            report_name=report_name,
            value_fn=lambda device: (
                device.heating_circuit_configs[circuit].lowering_room_target_temperature
            ),
            max_value_fn=lambda device: (
                device.heating_circuit_configs[circuit].normal_room_target_temperature
            ),
            set_value_fn=lambda device, value: device.heating_circuit_configs[
                circuit
            ].write(
                "lowering_room_target_temperature",
                value,
            ),
        ),
        NumberDescription(
            key="heating_curve",
            entity_category=EntityCategory.CONFIG,
            params=HEATING_CURVE,
            report_name=report_name,
            value_fn=lambda device: (
                device.heating_circuit_configs[circuit].heating_curve
            ),
            set_value_fn=lambda device, value: device.heating_circuit_configs[
                circuit
            ].write(
                "heating_curve",
                value,
            ),
        ),
        NumberDescription(
            key="summer_winter_switch_temperature",
            entity_category=EntityCategory.CONFIG,
            params=SUMMER_WINTER_SWITCH_TEMPERATURE,
            report_name=report_name,
            value_fn=lambda device: (
                device.heating_circuit_configs[circuit].summer_winter_switch_temperature
            ),
            set_value_fn=lambda device, value: device.heating_circuit_configs[
                circuit
            ].write(
                "summer_winter_switch_temperature",
                value,
            ),
        ),
        NumberDescription(
            key="constant_heating_temperature",
            entity_category=EntityCategory.CONFIG,
            params=CONST_TEMP_HEATING,
            report_name=report_name,
            value_fn=lambda device: (
                device.heating_circuit_configs[circuit].constant_heating_temperature
            ),
            set_value_fn=lambda device, value: device.heating_circuit_configs[
                circuit
            ].write(
                "constant_heating_temperature",
                value,
            ),
        ),
        NumberDescription(
            key="constant_heating_lowering_temperature",
            entity_category=EntityCategory.CONFIG,
            params=CONST_TEMP_HEATING,
            report_name=report_name,
            value_fn=lambda device: (
                device.heating_circuit_configs[
                    circuit
                ].constant_heating_lowering_temperature
            ),
            set_value_fn=lambda device, value: device.heating_circuit_configs[
                circuit
            ].write(
                "constant_heating_lowering_temperature",
                value,
            ),
        ),
        NumberDescription(
            key="constant_cooling_temperature",
            entity_category=EntityCategory.CONFIG,
            params=CONST_TEMP_COOLING,
            report_name=report_name,
            value_fn=lambda device: (
                device.heating_circuit_configs[circuit].constant_cooling_temperature
            ),
            set_value_fn=lambda device, value: device.heating_circuit_configs[
                circuit
            ].write(
                "constant_cooling_temperature",
                value,
            ),
        ),
    )


HEATING_CIRCUIT_ENTITIES: tuple[EntityDescription, ...] = _heating_circuit_entities(
    0,
    "heating_circuit",
)

HEATING_CIRCUIT_ENTITIES2: tuple[EntityDescription, ...] = _heating_circuit_entities(
    1,
    "heating_circuit2",
)

HEATING_CIRCUIT_ENTITIES3: tuple[EntityDescription, ...] = _heating_circuit_entities(
    2,
    "heating_circuit3",
)

HEATING_CIRCUIT_ENTITIES4: tuple[EntityDescription, ...] = _heating_circuit_entities(
    3,
    "heating_circuit4",
)

HEATING_CIRCUIT_ENTITIES5: tuple[EntityDescription, ...] = _heating_circuit_entities(
    4,
    "heating_circuit5",
)
