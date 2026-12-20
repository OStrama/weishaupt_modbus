"""Weishaupt heat pump entity descriptions."""

from operator import attrgetter

from weishaupt_modbus_client import (
    HeatPumpConfig,
    HeatPumpConfiguration,
    HeatPumpFault,
    HeatPumpOperation,
    HeatPumpRestMode,
    Weishaupt,
)

from custom_components.weishaupt_modbus.profiles import PumpLayout
from homeassistant.const import EntityCategory

from .description import (
    EntityDescription,
    NumberDescription,
    SelectDescription,
    SensorDescription,
)
from .params import (
    ENUM,
    NUMBER_FLOWRATE,
    NUMBER_PERCENTAGE,
    POWER,
    SENSOR_PERCENTAGE,
    TEMPERATURE,
)


def _heat_pump_config(device: Weishaupt) -> HeatPumpConfig:
    """Return the standard heat pump config component."""
    if device.heat_pump_config is None:
        raise RuntimeError("Heat pump configuration is unavailable for this layout")
    return device.heat_pump_config


_DE_ONES = (
    "null",
    "eins",
    "zwei",
    "drei",
    "vier",
    "fuenf",
    "sechs",
    "sieben",
    "acht",
    "neun",
    "zehn",
    "elf",
    "zwoelf",
    "dreizehn",
    "vierzehn",
    "fuenfzehn",
    "sechzehn",
    "siebzehn",
    "achtzehn",
    "neunzehn",
)
_DE_TENS = {
    2: "zwanzig",
    3: "dreissig",
    4: "vierzig",
    5: "fuenfzig",
    6: "sechzig",
    7: "siebzig",
    8: "achtzig",
    9: "neunzig",
}


def _de_number(value: int) -> str:
    """Return German number key for 0..200 matching existing translations."""
    if value < 20:
        return _DE_ONES[value]
    if value < 100:
        tens, ones = divmod(value, 10)
        if ones == 0:
            return _DE_TENS[tens]
        prefix = "ein" if ones == 1 else _DE_ONES[ones]
        return f"{prefix}und{_DE_TENS[tens]}"
    if value == 100:
        return "einhundert"
    if value < 200:
        return f"einhundert{_de_number(value - 100)}"
    return "zweihundert"


HEAT_PUMP_CONFIGURATION_OPTIONS: dict[int, str] = {
    HeatPumpConfiguration.NOT_CONFIGURED: "heat_pump_configuration_not_configured",
    HeatPumpConfiguration.HEATING: "heat_pump_configuration_heating",
    HeatPumpConfiguration.HEATING_COOLING: "heat_pump_configuration_heating_cooling_2",
    HeatPumpConfiguration.HEATING_COOLING_3: (
        "heat_pump_configuration_heating_cooling_3"
    ),
    HeatPumpConfiguration.HEATING_HOT_WATER: (
        "heat_pump_configuration_heating_hot_water"
    ),
}

HEAT_PUMP_REST_MODE_OPTIONS: dict[int, str] = {
    HeatPumpRestMode.OFF: "heat_pump_rest_mode_off",
    HeatPumpRestMode.LIMIT_80_PERCENT: "heat_pump_rest_mode_80_percent",
    HeatPumpRestMode.LIMIT_60_PERCENT: "heat_pump_rest_mode_60_percent",
    HeatPumpRestMode.LIMIT_40_PERCENT: "heat_pump_rest_mode_40_percent",
}

PUMP_START_TYPE_OPTIONS: dict[int, str] = {
    **{i: _de_number(i) for i in range(201)},
    -1: "minus_1",
    -32768: "idontknow",
}

HEAT_PUMP_ENTITIES: tuple[EntityDescription, ...] = (
    # Heat pump input
    SensorDescription(
        key="operation",
        report_name="heat_pump",
        params=ENUM,
        entity_category=EntityCategory.DIAGNOSTIC,
        options=HeatPumpOperation,
        value_fn=lambda device: device.heat_pump_input.operation,
    ),
    SensorDescription(
        key="fault",
        report_name="heat_pump",
        params=ENUM,
        entity_category=EntityCategory.DIAGNOSTIC,
        options=HeatPumpFault,
        value_fn=lambda device: device.heat_pump_input.fault,
    ),
    SensorDescription(
        key="power_request",
        report_name="heat_pump",
        params=SENSOR_PERCENTAGE,
        value_fn=lambda device: device.heat_pump_input.power_request,
    ),
    SensorDescription(
        key="flow_temperature",
        report_name="heat_pump",
        params=TEMPERATURE,
        value_fn=lambda device: device.heat_pump_input.flow_temperature,
    ),
    SensorDescription(
        key="return_temperature",
        report_name="heat_pump",
        params=TEMPERATURE,
        value_fn=lambda device: device.heat_pump_input.return_temperature,
    ),
    SensorDescription(
        key="evaporation_temperature",
        report_name="heat_pump",
        params=TEMPERATURE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda device: device.heat_pump_input.evaporation_temperature,
    ),
    SensorDescription(
        key="compressor_suction_temperature",
        report_name="heat_pump",
        params=TEMPERATURE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda device: device.heat_pump_input.compressor_suction_temperature,
    ),
    SensorDescription(
        key="diverter_temperature",
        report_name="heat_pump",
        params=TEMPERATURE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda device: device.heat_pump_input.diverter_temperature,
    ),
    SensorDescription(
        key="regenerative_flow_temperature",
        report_name="heat_pump",
        params=TEMPERATURE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda device: device.heat_pump_input.regenerative_flow_temperature,
    ),
    SensorDescription(
        key="buffer_temperature",
        report_name="heat_pump",
        params=TEMPERATURE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda device: device.heat_pump_input.buffer_temperature,
    ),
    SensorDescription(
        key="precise_flow_temperature",
        report_name="heat_pump",
        params=TEMPERATURE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda device: device.heat_pump_input.precise_flow_temperature,
    ),
    SensorDescription(
        key="power_consumption",
        report_name="heat_pump",
        params=POWER,
        value_fn=lambda device: device.heat_pump_input.power_consumption,
    ),
    # Heat pump configuration
    SelectDescription(
        key="configuration",
        report_name="heat_pump",
        options=HEAT_PUMP_CONFIGURATION_OPTIONS,
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value_fn=lambda device: _heat_pump_config(device).configuration,
        set_value_fn=lambda device, value: _heat_pump_config(device).write(
            "configuration",
            value,
        ),
    ),
    SelectDescription(
        key="rest_mode",
        report_name="heat_pump",
        options=HEAT_PUMP_REST_MODE_OPTIONS,
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda device: _heat_pump_config(device).rest_mode,
        set_value_fn=lambda device, value: _heat_pump_config(device).write(
            "rest_mode",
            value,
        ),
    ),
    SelectDescription(
        key="pump_start_type",
        report_name="heat_pump",
        options=PUMP_START_TYPE_OPTIONS,
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value_fn=lambda device: _heat_pump_config(device).pump_start_type,
        set_value_fn=lambda device, value: _heat_pump_config(device).write(
            "pump_start_type",
            value,
        ),
    ),
    NumberDescription(
        key="heating_pump_power_setpoint",
        report_name="heat_pump",
        params=NUMBER_PERCENTAGE,
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value_fn=lambda device: _heat_pump_config(device).heating_pump_power_setpoint,
        set_value_fn=lambda device, value: _heat_pump_config(device).write(
            "heating_pump_power_setpoint",
            value,
        ),
    ),
    NumberDescription(
        key="cooling_pump_power_setpoint",
        report_name="heat_pump",
        params=NUMBER_PERCENTAGE,
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value_fn=lambda device: _heat_pump_config(device).cooling_pump_power_setpoint,
        set_value_fn=lambda device, value: _heat_pump_config(device).write(
            "cooling_pump_power_setpoint",
            value,
        ),
    ),
    NumberDescription(
        key="hot_water_pump_power_setpoint",
        report_name="heat_pump",
        params=NUMBER_PERCENTAGE,
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value_fn=lambda device: _heat_pump_config(device).hot_water_pump_power_setpoint,
        set_value_fn=lambda device, value: _heat_pump_config(device).write(
            "hot_water_pump_power_setpoint",
            value,
        ),
    ),
    NumberDescription(
        key="defrost_pump_power_setpoint",
        report_name="heat_pump",
        params=NUMBER_PERCENTAGE,
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value_fn=lambda device: _heat_pump_config(device).defrost_pump_power_setpoint,
        set_value_fn=lambda device, value: _heat_pump_config(device).write(
            "defrost_pump_power_setpoint",
            value,
        ),
    ),
    NumberDescription(
        key="heating_flow_rate_setpoint",
        report_name="heat_pump",
        params=NUMBER_FLOWRATE,
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value_fn=lambda device: _heat_pump_config(device).heating_flow_rate_setpoint,
        set_value_fn=lambda device, value: _heat_pump_config(device).write(
            "heating_flow_rate_setpoint",
            value,
        ),
    ),
    NumberDescription(
        key="cooling_flow_rate_setpoint",
        report_name="heat_pump",
        params=NUMBER_FLOWRATE,
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value_fn=lambda device: _heat_pump_config(device).cooling_flow_rate_setpoint,
        set_value_fn=lambda device, value: _heat_pump_config(device).write(
            "cooling_flow_rate_setpoint",
            value,
        ),
    ),
    NumberDescription(
        key="hot_water_flow_rate_setpoint",
        report_name="heat_pump",
        params=NUMBER_FLOWRATE,
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value_fn=lambda device: _heat_pump_config(device).hot_water_flow_rate_setpoint,
        set_value_fn=lambda device, value: _heat_pump_config(device).write(
            "hot_water_flow_rate_setpoint",
            value,
        ),
    ),
)


def heat_pump_entities(layout: PumpLayout) -> tuple[EntityDescription, ...]:
    """Keep the standard layout unless the user explicitly selected a WSB."""
    if layout is PumpLayout.STANDARD:
        return HEAT_PUMP_ENTITIES
    inputs = tuple(e for e in HEAT_PUMP_ENTITIES if isinstance(e, SensorDescription))
    if layout is PumpLayout.WSB_UNVERIFIED:
        return inputs
    return inputs + tuple(
        SensorDescription(
            key=key,
            report_name="heat_pump",
            update_report="wsb_pump_settings",
            params=SENSOR_PERCENTAGE,
            entity_category=EntityCategory.DIAGNOSTIC,
            value_fn=attrgetter(f"wsb_pump_settings.{key}"),
        )
        for key in (
            "heating_pump_power_setpoint",
            "cooling_pump_power_setpoint",
            "hot_water_pump_power_setpoint",
        )
    )
