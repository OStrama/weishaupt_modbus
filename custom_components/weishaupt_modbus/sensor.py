"""Setting up sensor entities."""

import logging

from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .configentry import MyConfigEntry
from .modbus.descriptions.all import get_entities
from .modbus.descriptions.description import SensorDescription
from .modbus.entities import WeishauptSensor
from .webif.description.all import get_webif_entities
from .webif.description.description import WebifSensorDescription
from .webif.entity import WebifSensor

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: MyConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the sensor platform."""
    weishaupt_coordinator = config_entry.runtime_data.weishaupt_coordinator

    entities: list[WeishauptSensor | WebifSensor] = [
        WeishauptSensor(
            weishaupt_coordinator,
            description,
            config_entry,
        )
        for description in get_entities(config_entry)
        if isinstance(description, SensorDescription)
    ]

    webif_coordinator = config_entry.runtime_data.webif_coordinator
    if webif_coordinator is not None:  # pragma: no cover
        entities.extend(
            WebifSensor(
                webif_coordinator,
                description,
                config_entry,
            )
            for description in get_webif_entities(config_entry)
            if isinstance(description, WebifSensorDescription)
        )

    async_add_entities(entities)
