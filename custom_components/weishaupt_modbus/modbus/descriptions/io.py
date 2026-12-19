"""Weishaupt IO entity descriptions."""

from homeassistant.const import EntityCategory

from .description import EntityDescription, SelectDescription, SensorDescription
from .params import ENUM

IO_CONFIG_INPUT_OPTIONS: dict[int, str] = {
    i: f"io_config_input_{i}" for i in (*range(22), 65535)
}

IO_CONFIG_OUTPUT_OPTIONS: dict[int, str] = {
    i: f"io_config_output_{i}" for i in (*range(8), 65535)
}

IO_ENTITIES: tuple[EntityDescription, ...] = (
    SensorDescription(
        key="sensor_sg_ready_1",
        params=ENUM,
        report_name="io",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        options=(0, 1),
        value_fn=lambda device: device.io_input.sg_ready_1,
    ),
    SensorDescription(
        key="sensor_sg_ready_2",
        params=ENUM,
        report_name="io",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        options=(0, 1),
        value_fn=lambda device: device.io_input.sg_ready_2,
    ),
    SensorDescription(
        key="sensor_input_output_h1_2",
        params=ENUM,
        report_name="io",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        options=(0, 1),
        value_fn=lambda device: device.io_input.output_h1_2,
    ),
    SensorDescription(
        key="sensor_output_h1_3",
        params=ENUM,
        report_name="io",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        options=(0, 1),
        value_fn=lambda device: device.io_input.output_h1_3,
    ),
    SensorDescription(
        key="sensor_output_h1_4",
        params=ENUM,
        report_name="io",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        options=(0, 1),
        value_fn=lambda device: device.io_input.output_h1_4,
    ),
    SensorDescription(
        key="sensor_output_h1_5",
        params=ENUM,
        report_name="io",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        options=(0, 1),
        value_fn=lambda device: device.io_input.output_h1_5,
    ),
    SensorDescription(
        key="sensor_input_de1",
        params=ENUM,
        report_name="io",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        options=(0, 1),
        value_fn=lambda device: device.io_input.input_de1,
    ),
    SensorDescription(
        key="sensor_input_de2",
        params=ENUM,
        report_name="io",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        options=(0, 1),
        value_fn=lambda device: device.io_input.input_de2,
    ),
    SelectDescription(
        key="select_sg_ready_1",
        options=IO_CONFIG_INPUT_OPTIONS,
        report_name="io",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.io_config.sg_ready_1,
        set_value_fn=lambda device, value: device.io_config.write(
            "sg_ready_1",
            value,
        ),
    ),
    SelectDescription(
        key="select_sg_ready_2",
        options=IO_CONFIG_INPUT_OPTIONS,
        report_name="io",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.io_config.sg_ready_2,
        set_value_fn=lambda device, value: device.io_config.write(
            "sg_ready_2",
            value,
        ),
    ),
    SelectDescription(
        key="select_output_h1_2",
        options=IO_CONFIG_OUTPUT_OPTIONS,
        report_name="io",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.io_config.output_h1_2,
        set_value_fn=lambda device, value: device.io_config.write(
            "output_h1_2",
            value,
        ),
    ),
    SelectDescription(
        key="select_output_h1_3",
        options=IO_CONFIG_OUTPUT_OPTIONS,
        report_name="io",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.io_config.output_h1_3,
        set_value_fn=lambda device, value: device.io_config.write(
            "output_h1_3",
            value,
        ),
    ),
    SelectDescription(
        key="select_output_h1_4",
        options=IO_CONFIG_OUTPUT_OPTIONS,
        report_name="io",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.io_config.output_h1_4,
        set_value_fn=lambda device, value: device.io_config.write(
            "output_h1_4",
            value,
        ),
    ),
    SelectDescription(
        key="select_output_h1_5",
        options=IO_CONFIG_OUTPUT_OPTIONS,
        report_name="io",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.io_config.output_h1_5,
        set_value_fn=lambda device, value: device.io_config.write(
            "output_h1_5",
            value,
        ),
    ),
    SelectDescription(
        key="select_input_de1",
        options=IO_CONFIG_INPUT_OPTIONS,
        report_name="io",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.io_config.input_de1,
        set_value_fn=lambda device, value: device.io_config.write(
            "input_de1",
            value,
        ),
    ),
    SelectDescription(
        key="select_input_de2",
        options=IO_CONFIG_INPUT_OPTIONS,
        report_name="io",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.io_config.input_de2,
        set_value_fn=lambda device, value: device.io_config.write(
            "input_de2",
            value,
        ),
    ),
)
