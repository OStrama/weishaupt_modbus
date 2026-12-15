"""Weishaupt device model."""

from collections.abc import Iterable
import logging
from typing import TYPE_CHECKING, Any

from modbus_connection import ModbusUnit
from modbus_connection.exceptions import (
    IllegalDataAddressError,
    IllegalFunctionError,
    ReadBlock,
)
from modbus_connection.model import Component, ResolvedField

from custom_components.weishaupt_modbus.profiles import PumpLayout

from .domestic_hot_water import DomesticHotWaterConfig, DomesticHotWaterInput
from .heat_pump import HeatPumpConfig, HeatPumpInput, WsbPumpSettings
from .heating_circuit import HeatingCircuitConfig, HeatingCircuitInput
from .io import IOConfig, IOInput
from .second_heat_source import SecondHeatSourceConfig, SecondHeatSourceInput
from .stats import StatisticsInput
from .system import SystemConfig, SystemStatus

_LOGGER = logging.getLogger(__name__)

if TYPE_CHECKING:
    from modbus_connection.model import Device, UpdateReport
else:
    try:
        from modbus_connection.model import Device, UpdateReport
    except ImportError:  # pragma: no cover
        from .modbus_connection_device import Device, UpdateReport

        _LOGGER.warning("Using local Device/UpdateReport compatibility implementation")

HEATING_CIRCUIT_COUNT = 5
HEATING_CIRCUIT_STRIDE = 100

# Maps each logical subsystem name to its (input_attr, config_attr) pair.
_SUBSYSTEMS: dict[str, tuple[str, str | None]] = {
    "system": ("system_input", "system_config"),
    "heat_pump": ("heat_pump_input", "heat_pump_config"),
    "heating_circuit": ("heating_circuit_input", "heating_circuit_config"),
    "heating_circuit2": ("heating_circuit2_input", "heating_circuit2_config"),
    "heating_circuit3": ("heating_circuit3_input", "heating_circuit3_config"),
    "heating_circuit4": ("heating_circuit4_input", "heating_circuit4_config"),
    "heating_circuit5": ("heating_circuit5_input", "heating_circuit5_config"),
    "domestic_hot_water": ("domestic_hot_water_input", "domestic_hot_water_config"),
    "second_heat_source": ("second_heat_source_input", "second_heat_source_config"),
    "statistics": ("statistics_input", None),
    "io": ("io_input", "io_config"),
}


def _overlaps(field: ResolvedField, block: ReadBlock) -> bool:
    """Return whether ``field`` (or its scale register) overlaps ``block``."""
    if field.space != block.space:
        return False
    block_end = block.address + block.count
    if field.address < block_end and field.address + field.count > block.address:
        return True
    return (
        field.scale_address is not None
        and block.address <= field.scale_address < block_end
    )


async def _can_read(
    unit: ModbusUnit,
    space: str,
    address: int,
    count: int,
) -> bool:
    """Return False if the controller refuses the address or function."""
    try:
        match space:
            case "holding":
                await unit.read_holding_registers(address, count)
            case "input":
                await unit.read_input_registers(address, count)
            case "coil":
                await unit.read_coils(address, count)
            case "discrete":
                await unit.read_discrete_inputs(address, count)
            case _:
                raise ValueError(f"Unsupported Modbus space: {space!r}")
    except (IllegalDataAddressError, IllegalFunctionError):
        return False
    return True


async def _probe_component(component: Component) -> bool:
    """Probe ``component`` once and drop registers the device rejects.

    Returns True if at least one field is supported, False if none is.
    """
    kept = list(component.resolved_fields)
    if not kept:
        return False

    while kept:
        try:
            await component.async_update(notify=False)
        except (IllegalDataAddressError, IllegalFunctionError) as err:
            block = err.block
            if block is None:
                candidates = kept
            else:
                candidates = [
                    name
                    for name in kept
                    if _overlaps(component.resolved_fields[name], block)
                ] or kept

            unsupported: set[str] = set()
            for name in candidates:
                rf = component.resolved_fields[name]
                ok = await _can_read(
                    component.modbus_unit,
                    rf.space,
                    rf.address,
                    rf.count,
                )
                if ok and rf.scale_address is not None:
                    ok = await _can_read(
                        component.modbus_unit,
                        rf.space,
                        rf.scale_address,
                        1,
                    )
                if not ok:
                    unsupported.add(name)

            if not unsupported:
                # Every single field in the failing block was readable on its own,
                # so the controller refused the multi-register block itself.
                raise

            _LOGGER.debug(
                "%s: dropping unsupported fields: %s",
                type(component).__name__,
                sorted(unsupported),
            )
            kept = [name for name in kept if name not in unsupported]
            component.restrict_fields(kept)
        else:
            return True

    return False


class Weishaupt(Device):
    """Weishaupt WBB device reached through a ModbusUnit."""

    def __init__(
        self,
        unit: Any,
        readings: Iterable[str],
        *,
        pump_layout: PumpLayout = PumpLayout.STANDARD,
    ) -> None:
        """__init__ ."""
        super().__init__(unit)
        self._readings = tuple(readings)

        self.system_input = SystemStatus(unit)
        self.system_config = SystemConfig(unit)

        self.heat_pump_input = HeatPumpInput(unit)
        if pump_layout is PumpLayout.STANDARD:
            self.heat_pump_config = HeatPumpConfig(unit)
        elif pump_layout is PumpLayout.WSB_43103:
            self.wsb_pump_settings = WsbPumpSettings(unit)

        self.heating_circuit_inputs = tuple(
            HeatingCircuitInput(unit, base_offset=i * HEATING_CIRCUIT_STRIDE)
            for i in range(HEATING_CIRCUIT_COUNT)
        )
        self.heating_circuit_configs = tuple(
            HeatingCircuitConfig(unit, base_offset=i * HEATING_CIRCUIT_STRIDE)
            for i in range(HEATING_CIRCUIT_COUNT)
        )
        self.heating_circuit_input = self.heating_circuit_inputs[0]
        self.heating_circuit_config = self.heating_circuit_configs[0]
        self.heating_circuit2_input = self.heating_circuit_inputs[1]
        self.heating_circuit2_config = self.heating_circuit_configs[1]
        self.heating_circuit3_input = self.heating_circuit_inputs[2]
        self.heating_circuit3_config = self.heating_circuit_configs[2]
        self.heating_circuit4_input = self.heating_circuit_inputs[3]
        self.heating_circuit4_config = self.heating_circuit_configs[3]
        self.heating_circuit5_input = self.heating_circuit_inputs[4]
        self.heating_circuit5_config = self.heating_circuit_configs[4]

        self.domestic_hot_water_input = DomesticHotWaterInput(unit)
        self.domestic_hot_water_config = DomesticHotWaterConfig(unit)

        self.second_heat_source_input = SecondHeatSourceInput(unit)
        self.second_heat_source_config = SecondHeatSourceConfig(unit)

        self.statistics_input = StatisticsInput(unit)

        self.io_input = IOInput(unit)
        self.io_config = IOConfig(unit)

        self._input_attrs: list[str] = []
        self._config_attrs: list[str] = []
        for name in self._readings:
            if name not in _SUBSYSTEMS:
                raise ValueError(f"Unknown Weishaupt subsystem: {name!r}")
            input_attr, config_attr = _SUBSYSTEMS[name]
            self._input_attrs.append(input_attr)
            if name == "heat_pump" and pump_layout is not PumpLayout.STANDARD:
                # Never probe generic writable fields at conflicting WSB addresses.
                if pump_layout is PumpLayout.WSB_43103:
                    self._config_attrs.append("wsb_pump_settings")
                continue
            if config_attr is not None:
                self._config_attrs.append(config_attr)

    async def _async_setup(self) -> None:
        """Probe active input and config components once."""
        active_inputs: list[str] = []
        for attr in self._input_attrs:
            if await _probe_component(getattr(self, attr)):
                active_inputs.append(attr)
            else:
                _LOGGER.debug("Disabling unsupported component: %s", attr)

        active_configs: list[str] = []
        for attr in self._config_attrs:
            if await _probe_component(getattr(self, attr)):
                active_configs.append(attr)
            else:
                _LOGGER.debug("Disabling unsupported component: %s", attr)

        self._input_attrs = active_inputs
        self._config_attrs = active_configs

    async def async_update_readings(
        self,
        report: UpdateReport | None = None,
    ) -> UpdateReport:
        """Refresh input registers (measured values)."""
        await self.async_ensure_setup()
        return await self.async_poll(self._input_attrs, report)

    async def async_update_settings(
        self,
        report: UpdateReport | None = None,
    ) -> UpdateReport:
        """Refresh holding registers (configuration values)."""
        await self.async_ensure_setup()
        return await self.async_poll(self._config_attrs, report)

    async def async_update(self) -> UpdateReport:
        """Refresh all active readings and settings."""
        report = await self.async_update_readings()
        return await self.async_update_settings(report)
