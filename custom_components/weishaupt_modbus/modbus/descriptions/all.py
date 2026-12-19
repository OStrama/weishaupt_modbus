"""All entities from the different modules."""

from custom_components.weishaupt_modbus.configentry import MyConfigEntry
from custom_components.weishaupt_modbus.const import CONF
from custom_components.weishaupt_modbus.profiles import pump_layout

from .calculated import CALCULATERD_ENTITIES
from .description import EntityDescription
from .domestic_hot_water import DOMESTIC_HOT_WATER_ENTITIES
from .heat_pump import heat_pump_entities
from .heating_circuit import (
    HEATING_CIRCUIT_ENTITIES,
    HEATING_CIRCUIT_ENTITIES2,
    HEATING_CIRCUIT_ENTITIES3,
    HEATING_CIRCUIT_ENTITIES4,
    HEATING_CIRCUIT_ENTITIES5,
)
from .io import IO_ENTITIES
from .second_heat_source import SECOND_HEAT_SOURCE_ENTITIES
from .stats import STATISTICS_ENTITIES
from .system import SYSTEM_ENTITIES


def get_entities(entry: MyConfigEntry) -> tuple[EntityDescription, ...]:
    """Get all entities for the given config entry."""

    readings = (
        SYSTEM_ENTITIES
        + heat_pump_entities(pump_layout(entry.data))
        + HEATING_CIRCUIT_ENTITIES
        + DOMESTIC_HOT_WATER_ENTITIES
        + SECOND_HEAT_SOURCE_ENTITIES
        + STATISTICS_ENTITIES
        + CALCULATERD_ENTITIES
        + IO_ENTITIES
    )
    if entry.data.get(CONF.HK2, False) is True:
        readings += HEATING_CIRCUIT_ENTITIES2
    if entry.data.get(CONF.HK3, False) is True:
        readings += HEATING_CIRCUIT_ENTITIES3
    if entry.data.get(CONF.HK4, False) is True:
        readings += HEATING_CIRCUIT_ENTITIES4
    if entry.data.get(CONF.HK5, False) is True:
        readings += HEATING_CIRCUIT_ENTITIES5
    return readings
