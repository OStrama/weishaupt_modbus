"""Weishaupt second heat source entity descriptions."""

from custom_components.weishaupt_modbus.modbus.weishaupt_modbus_client.model.enums import (
    ElectricHeater1Configuration,
    ElectricHeater2Configuration,
    SecondHeatSourceConfiguration,
    SecondHeatSourceStatus,
)
from homeassistant.const import EntityCategory

from .description import (
    EntityDescription,
    NumberDescription,
    SelectDescription,
    SensorDescription,
)
from .params import BIVALENCE_TEMPERATURE, EMPTY, ENUM, TIME_HOURS

SECOND_HEAT_SOURCE_CONFIGURATION_OPTIONS: dict[int, str] = {
    SecondHeatSourceConfiguration.CONFIGURATION_0: (
        "second_heat_source_configuration_0"
    ),
    SecondHeatSourceConfiguration.CONFIGURATION_1: (
        "second_heat_source_configuration_1"
    ),
    SecondHeatSourceConfiguration.CONFIGURATION_255: (
        "second_heat_source_configuration_255"
    ),
}

ELECTRIC_HEATER_1_CONFIGURATION_OPTIONS: dict[int, str] = {
    ElectricHeater1Configuration.ENABLED: (
        "second_heat_source_electric_heater_1_configuration_enabled"
    ),
    ElectricHeater1Configuration.OFF: (
        "second_heat_source_electric_heater_1_configuration_disabled"
    ),
}

ELECTRIC_HEATER_2_CONFIGURATION_OPTIONS: dict[int, str] = {
    ElectricHeater2Configuration.ENABLED: (
        "second_heat_source_electric_heater_2_configuration_enabled"
    ),
    ElectricHeater2Configuration.OFF: (
        "second_heat_source_electric_heater_2_configuration_disabled"
    ),
}

SECOND_HEAT_SOURCE_ENTITIES: tuple[EntityDescription, ...] = (
    SensorDescription(
        key="status",
        params=ENUM,
        report_name="second_heat_source",
        entity_category=EntityCategory.DIAGNOSTIC,
        options=SecondHeatSourceStatus,
        value_fn=lambda device: device.second_heat_source_input.status,
    ),
    SensorDescription(
        key="electric_heater_1_switch_cycles",
        params=EMPTY,
        report_name="second_heat_source",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda device: (
            device.second_heat_source_input.electric_heater_1_switch_cycles
        ),
    ),
    SensorDescription(
        key="electric_heater_1_operating_hours",
        params=TIME_HOURS,
        report_name="second_heat_source",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda device: (
            device.second_heat_source_input.electric_heater_1_operating_hours
        ),
    ),
    SensorDescription(
        key="electric_heater_1_status",
        params=ENUM,
        report_name="second_heat_source",
        entity_category=EntityCategory.DIAGNOSTIC,
        options=SecondHeatSourceStatus,
        value_fn=lambda device: (
            device.second_heat_source_input.electric_heater_1_status
        ),
    ),
    SensorDescription(
        key="electric_heater_2_status",
        params=ENUM,
        report_name="second_heat_source",
        entity_category=EntityCategory.DIAGNOSTIC,
        options=SecondHeatSourceStatus,
        value_fn=lambda device: (
            device.second_heat_source_input.electric_heater_2_status
        ),
    ),
    SensorDescription(
        key="electric_heater_2_switch_cycles",
        params=EMPTY,
        report_name="second_heat_source",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda device: (
            device.second_heat_source_input.electric_heater_2_switch_cycles
        ),
    ),
    SensorDescription(
        key="electric_heater_2_operating_hours",
        params=TIME_HOURS,
        report_name="second_heat_source",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda device: (
            device.second_heat_source_input.electric_heater_2_operating_hours
        ),
    ),
    SelectDescription(
        key="configuration",
        options=SECOND_HEAT_SOURCE_CONFIGURATION_OPTIONS,
        report_name="second_heat_source",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.second_heat_source_config.configuration,
        set_value_fn=lambda device, value: device.second_heat_source_config.write(
            "configuration",
            value,
        ),
    ),
    SelectDescription(
        key="electric_heater_1_configuration",
        options=ELECTRIC_HEATER_1_CONFIGURATION_OPTIONS,
        report_name="second_heat_source",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value_fn=lambda device: (
            device.second_heat_source_config.electric_heater_1_configuration
        ),
        set_value_fn=lambda device, value: device.second_heat_source_config.write(
            "electric_heater_1_configuration",
            value,
        ),
    ),
    SelectDescription(
        key="electric_heater_2_configuration",
        options=ELECTRIC_HEATER_2_CONFIGURATION_OPTIONS,
        report_name="second_heat_source",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value_fn=lambda device: (
            device.second_heat_source_config.electric_heater_2_configuration
        ),
        set_value_fn=lambda device, value: device.second_heat_source_config.write(
            "electric_heater_2_configuration",
            value,
        ),
    ),
    NumberDescription(
        key="limit_temperature",
        params=BIVALENCE_TEMPERATURE,
        report_name="second_heat_source",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda device: device.second_heat_source_config.limit_temperature,
        set_value_fn=lambda device, value: device.second_heat_source_config.write(
            "limit_temperature",
            value,
        ),
    ),
    NumberDescription(
        key="bivalence_temperature",
        params=BIVALENCE_TEMPERATURE,
        report_name="second_heat_source",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda device: device.second_heat_source_config.bivalence_temperature,
        set_value_fn=lambda device, value: device.second_heat_source_config.write(
            "bivalence_temperature",
            value,
        ),
    ),
    NumberDescription(
        key="bivalence_temperature_hot_water",
        params=BIVALENCE_TEMPERATURE,
        report_name="second_heat_source",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda device: (
            device.second_heat_source_config.bivalence_temperature_hot_water
        ),
        set_value_fn=lambda device, value: device.second_heat_source_config.write(
            "bivalence_temperature_hot_water",
            value,
        ),
    ),
)
