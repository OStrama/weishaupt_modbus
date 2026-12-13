"""Weishaupt heating circuit entity descriptions."""

from custom_components.weishaupt_modbus.kennfeld.kennfeld import PowerMap
from custom_components.weishaupt_modbus.modbus.coordinator import WeishauptCoordinator

from .description import EntityDescription, SensorDescription
from .params import COP, POWER, TEMPERATURE


def calculate_thermal_power(
    coordinator: WeishauptCoordinator,
    powermap: PowerMap,
) -> float | None:
    """Calculate thermal power."""
    device = coordinator.device

    power_request = device.heat_pump_input.power_request
    intake_temperature = device.system_input.intake_temperature
    flow_temperature = device.heat_pump_input.flow_temperature

    if power_request is None or intake_temperature is None or flow_temperature is None:
        return None

    power = powermap.map(
        intake_temperature * 10,
        flow_temperature * 10,
    )

    if power is None:
        return None

    return power_request / 100 * power


def round_cop(value: float | None) -> float | None:
    """Round a COP value."""
    if value is None:
        return None

    return round(value, 2)


CALCULATERD_ENTITIES: tuple[EntityDescription, ...] = (
    SensorDescription(
        key="thermal_power",
        params=POWER,
        report_name="heat_pump",
        value_fn=lambda device: None,
        calculated_value_fn=calculate_thermal_power,
    ),
    SensorDescription(
        key="daily_cop",
        params=COP,
        report_name="statistics",
        value_fn=lambda device: round_cop(device.statistics_input.daily_cop),
    ),
    SensorDescription(
        key="yesterday_cop",
        params=COP,
        report_name="statistics",
        value_fn=lambda device: round_cop(device.statistics_input.yesterday_cop),
    ),
    SensorDescription(
        key="monthly_cop",
        params=COP,
        report_name="statistics",
        value_fn=lambda device: round_cop(device.statistics_input.monthly_cop),
    ),
    SensorDescription(
        key="yearly_cop",
        params=COP,
        report_name="statistics",
        value_fn=lambda device: round_cop(device.statistics_input.yearly_cop),
    ),
    SensorDescription(
        key="temperature_spread",
        report_name="heat_pump",
        params=TEMPERATURE,
        value_fn=lambda device: device.heat_pump_input.temperature_spread,
    ),
)
