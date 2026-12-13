"""Select."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .configentry import MyConfigEntry
from .modbus.descriptions.all import get_entities
from .modbus.descriptions.description import SelectDescription
from .modbus.entities import WeishauptSelect

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: MyConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the select platform."""
    weishaupt_coordinator = config_entry.runtime_data.weishaupt_coordinator

    entities = [
        WeishauptSelect(
            weishaupt_coordinator,
            description,
            config_entry,
        )
        for description in get_entities(config_entry)
        if isinstance(description, SelectDescription)
    ]

    async_add_entities(entities)
