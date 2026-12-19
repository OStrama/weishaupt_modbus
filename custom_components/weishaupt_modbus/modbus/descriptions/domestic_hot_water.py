"""Weishaupt domestic hot water entity descriptions."""

from custom_components.weishaupt_modbus.modbus.weishaupt_modbus_client.model.enums import (
    DomesticHotWaterConfiguration,
)
from homeassistant.const import EntityCategory

from .description import (
    EntityDescription,
    NumberDescription,
    SelectDescription,
    SensorDescription,
)
from .params import SGR_RAISE, TEMPERATURE, WW_TEMP

DHW_CONFIGURATION_OPTIONS: dict[int, str] = {
    DomesticHotWaterConfiguration.OFF: "domestic_hot_water_configuration_off",
    DomesticHotWaterConfiguration.DIVERTER_VALVE: (
        "domestic_hot_water_configuration_diverter_valve"
    ),
    DomesticHotWaterConfiguration.PUMP: "domestic_hot_water_configuration_pump",
}

DHW_PUSH_OPTIONS: dict[int, str] = {
    0: "domestic_hot_water_push_off",
    **{minutes: f"domestic_hot_water_push_{minutes}" for minutes in range(5, 245, 5)},
}

DOMESTIC_HOT_WATER_ENTITIES: tuple[EntityDescription, ...] = (
    SensorDescription(
        key="target_temperature",
        params=TEMPERATURE,
        report_name="domestic_hot_water",
        value_fn=lambda device: device.domestic_hot_water_input.target_temperature,
    ),
    SensorDescription(
        key="temperature",
        params=TEMPERATURE,
        report_name="domestic_hot_water",
        value_fn=lambda device: device.domestic_hot_water_input.temperature,
    ),
    SelectDescription(
        key="configuration",
        options=DHW_CONFIGURATION_OPTIONS,
        report_name="domestic_hot_water",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.domestic_hot_water_config.configuration,
        set_value_fn=lambda device, value: device.domestic_hot_water_config.write(
            "configuration",
            value,
        ),
    ),
    SelectDescription(
        key="push",
        options=DHW_PUSH_OPTIONS,
        report_name="domestic_hot_water",
        value_fn=lambda device: device.domestic_hot_water_config.push,
        set_value_fn=lambda device, value: device.domestic_hot_water_config.write(
            "push",
            value,
        ),
    ),
    NumberDescription(
        key="normal_temperature",
        entity_category=EntityCategory.CONFIG,
        params=WW_TEMP,
        report_name="domestic_hot_water",
        value_fn=lambda device: device.domestic_hot_water_config.normal_temperature,
        min_value_fn=lambda device: (
            device.domestic_hot_water_config.lowering_temperature
        ),
        set_value_fn=lambda device, value: device.domestic_hot_water_config.write(
            "normal_temperature",
            value,
        ),
    ),
    NumberDescription(
        key="lowering_temperature",
        entity_category=EntityCategory.CONFIG,
        params=WW_TEMP,
        report_name="domestic_hot_water",
        value_fn=lambda device: device.domestic_hot_water_config.lowering_temperature,
        max_value_fn=lambda device: device.domestic_hot_water_config.normal_temperature,
        set_value_fn=lambda device, value: device.domestic_hot_water_config.write(
            "lowering_temperature",
            value,
        ),
    ),
    NumberDescription(
        key="sg_ready_raise",
        entity_category=EntityCategory.CONFIG,
        params=SGR_RAISE,
        report_name="domestic_hot_water",
        value_fn=lambda device: device.domestic_hot_water_config.sg_ready_raise,
        set_value_fn=lambda device, value: device.domestic_hot_water_config.write(
            "sg_ready_raise",
            value,
        ),
    ),
)
