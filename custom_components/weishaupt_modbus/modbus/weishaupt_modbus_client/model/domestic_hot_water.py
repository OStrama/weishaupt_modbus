"""Weishaupt domestic hot water register models."""

from modbus_connection.model import enum, gauge, integer

from .component import WeishauptComponent
from .enums import DomesticHotWaterConfiguration
from .register_values import sensor_temperature


class DomesticHotWaterInput(WeishauptComponent):
    """Weishaupt domestic hot water input registers."""

    register_space = "input"

    target_temperature = gauge(
        32101,
        0.1,
        unit="°C",
        nan=32768,
    )

    temperature = sensor_temperature(32102)


class DomesticHotWaterConfig(WeishauptComponent):
    """Weishaupt domestic hot water configuration registers."""

    configuration = enum(
        42101,
        DomesticHotWaterConfiguration,
        writable=True,
    )

    push = integer(
        42102,
        writable=True,
    )

    normal_temperature = gauge(
        42103,
        0.1,
        unit="°C",
        nan=32768,
        writable=True,
    )

    lowering_temperature = gauge(
        42104,
        0.1,
        unit="°C",
        nan=32768,
        writable=True,
    )

    sg_ready_raise = gauge(
        42105,
        0.1,
        unit="°C",
        nan=32768,
        writable=True,
    )
