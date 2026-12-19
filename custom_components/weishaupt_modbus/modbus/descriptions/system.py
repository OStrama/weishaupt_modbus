"""Weishaupt system entity descriptions."""

from custom_components.weishaupt_modbus.modbus.weishaupt_modbus_client.model.enums import (
    SysError,
    SysOperatingDisplay,
    SysOperatingMode,
)
from homeassistant.const import EntityCategory

from .description import (
    EntityDescription,
    NumberDescription,
    SelectDescription,
    SensorDescription,
)
from .params import ENUM, PV_POWER, TEMPERATURE

SYSTEM_OPERATION_MODE_OPTIONS: dict[int, str] = {
    SysOperatingMode.AUTOMATIC: "system_operating_mode_automatic",
    SysOperatingMode.HEATING: "system_operating_mode_heating",
    SysOperatingMode.COOLING: "system_operating_mode_cooling",
    SysOperatingMode.SUMMER: "system_operating_mode_summer",
    SysOperatingMode.STANDBY: "system_operating_mode_standby",
    SysOperatingMode.SECOND_HEAT_SOURCE: "system_operating_mode_second_heat_source",
}

SYSTEM_ENTITIES: tuple[EntityDescription, ...] = (
    SensorDescription(
        key="outside_temperature",
        params=TEMPERATURE,
        report_name="system",
        value_fn=lambda device: device.system_input.outside_temperature,
    ),
    SensorDescription(
        key="intake_temperature",
        params=TEMPERATURE,
        report_name="system",
        value_fn=lambda device: device.system_input.intake_temperature,
    ),
    SensorDescription(
        key="error",
        params=ENUM,
        report_name="system",
        entity_category=EntityCategory.DIAGNOSTIC,
        options=SysError,
        value_fn=lambda device: device.system_input.error,
    ),
    SensorDescription(
        key="warning",
        params=ENUM,
        report_name="system",
        entity_category=EntityCategory.DIAGNOSTIC,
        options=SysError,
        value_fn=lambda device: device.system_input.warning,
    ),
    SensorDescription(
        key="error_free",
        params=ENUM,
        report_name="system",
        entity_category=EntityCategory.DIAGNOSTIC,
        options=(0, 1),
        value_fn=lambda device: device.system_input.error_free,
    ),
    SensorDescription(
        key="operating_display",
        params=ENUM,
        report_name="system",
        entity_category=EntityCategory.DIAGNOSTIC,
        options=SysOperatingDisplay,
        value_fn=lambda device: device.system_input.operating_display,
    ),
    SelectDescription(
        key="operating_mode",
        options=SYSTEM_OPERATION_MODE_OPTIONS,
        report_name="system",
        value_fn=lambda device: device.system_config.operating_mode,
        set_value_fn=lambda device, value: device.system_config.write(
            "operating_mode",
            value,
        ),
    ),
    NumberDescription(
        key="pv_setpoint",
        params=PV_POWER,
        report_name="system",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda device: device.system_config.pv_setpoint,
        set_value_fn=lambda device, value: device.system_config.write(
            "pv_setpoint",
            value,
        ),
    ),
)
