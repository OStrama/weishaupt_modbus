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
from modbus_connection.model import Component, ComponentGroup, ResolvedField

from .domestic_hot_water import DomesticHotWaterConfig, DomesticHotWaterInput
from .heat_pump import HeatPumpConfig, HeatPumpInput
from .heating_circuit import HeatingCircuitConfigs, HeatingCircuitInputs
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
    except IllegalDataAddressError, IllegalFunctionError:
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

    def __init__(self, unit: Any, readings: Iterable[str]) -> None:
        """__init__ ."""
        super().__init__(unit)
        self._readings = tuple(readings)
        self._group_members: dict[str, tuple[Component, ...]] = {}

        def make_group(name: str, *components: Component) -> ComponentGroup:
            self._group_members[name] = components
            return ComponentGroup(unit, components)

        self.system_config = SystemConfig(unit)
        self.system_input = SystemStatus(unit)
        self.system: ComponentGroup | None = make_group(
            "system",
            self.system_config,
            self.system_input,
        )

        self.heat_pump_config = HeatPumpConfig(unit)
        self.heat_pump_input = HeatPumpInput(unit)
        self.heat_pump: ComponentGroup | None = make_group(
            "heat_pump",
            self.heat_pump_config,
            self.heat_pump_input,
        )

        self.heating_circuit_configs = HeatingCircuitConfigs(unit)
        self.heating_circuit_inputs = HeatingCircuitInputs(unit)

        self.heating_circuit_config = self.heating_circuit_configs.heating_circuits[0]
        self.heating_circuit_input = self.heating_circuit_inputs.heating_circuits[0]
        self.heating_circuit: ComponentGroup | None = make_group(
            "heating_circuit",
            self.heating_circuit_config,
            self.heating_circuit_input,
        )

        self.heating_circuit_config2 = self.heating_circuit_configs.heating_circuits[1]
        self.heating_circuit_input2 = self.heating_circuit_inputs.heating_circuits[1]
        self.heating_circuit2: ComponentGroup | None = make_group(
            "heating_circuit2",
            self.heating_circuit_config2,
            self.heating_circuit_input2,
        )

        self.heating_circuit_config3 = self.heating_circuit_configs.heating_circuits[2]
        self.heating_circuit_input3 = self.heating_circuit_inputs.heating_circuits[2]
        self.heating_circuit3: ComponentGroup | None = make_group(
            "heating_circuit3",
            self.heating_circuit_config3,
            self.heating_circuit_input3,
        )

        self.heating_circuit_config4 = self.heating_circuit_configs.heating_circuits[3]
        self.heating_circuit_input4 = self.heating_circuit_inputs.heating_circuits[3]
        self.heating_circuit4: ComponentGroup | None = make_group(
            "heating_circuit4",
            self.heating_circuit_config4,
            self.heating_circuit_input4,
        )

        self.heating_circuit_config5 = self.heating_circuit_configs.heating_circuits[4]
        self.heating_circuit_input5 = self.heating_circuit_inputs.heating_circuits[4]
        self.heating_circuit5: ComponentGroup | None = make_group(
            "heating_circuit5",
            self.heating_circuit_config5,
            self.heating_circuit_input5,
        )

        self.domestic_hot_water_config = DomesticHotWaterConfig(unit)
        self.domestic_hot_water_input = DomesticHotWaterInput(unit)
        self.domestic_hot_water: ComponentGroup | None = make_group(
            "domestic_hot_water",
            self.domestic_hot_water_config,
            self.domestic_hot_water_input,
        )

        self.second_heat_source_config = SecondHeatSourceConfig(unit)
        self.second_heat_source_input = SecondHeatSourceInput(unit)
        self.second_heat_source: ComponentGroup | None = make_group(
            "second_heat_source",
            self.second_heat_source_config,
            self.second_heat_source_input,
        )

        self.statistics_input = StatisticsInput(unit)
        self.statistics: ComponentGroup | None = make_group(
            "statistics",
            self.statistics_input,
        )

        self.io_config = IOConfig(unit)
        self.io_input = IOInput(unit)
        self.io: ComponentGroup | None = make_group(
            "io",
            self.io_config,
            self.io_input,
        )

    async def _async_setup(self) -> None:
        """Probe active groups once and exclude unsupported registers."""
        for name in self._readings:
            members = self._group_members.get(name)
            if not members:
                continue
            any_supported = False
            for component in members:
                if await _probe_component(component):
                    any_supported = True
            if not any_supported:
                _LOGGER.debug("Disabling unsupported group: %s", name)
                setattr(self, name, None)

    async def async_update(self) -> UpdateReport:
        """Refresh all device data."""
        return await self.async_poll(self._readings)
