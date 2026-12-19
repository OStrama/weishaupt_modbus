"""Entity descriptions for the Weishaupt integration."""

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from enum import IntEnum

from custom_components.weishaupt_modbus.kennfeld.kennfeld import PowerMap
from custom_components.weishaupt_modbus.modbus.coordinator import WeishauptCoordinator
from custom_components.weishaupt_modbus.modbus.weishaupt_modbus_client.model.device import (
    Weishaupt,
)
from homeassistant.const import EntityCategory

from .params import NumberParams, SensorParams


@dataclass(frozen=True, kw_only=True)
class SensorDescription:
    """Describe a Weishaupt sensor."""

    key: str
    report_name: str
    params: SensorParams
    update_report: str | None = None
    entity_category: EntityCategory | None = None
    entity_registry_enabled_default: bool = True
    options: tuple[int, ...] | type[IntEnum] | None = None
    value_fn: Callable[[Weishaupt], float | str | None]
    calculated_value_fn: (
        Callable[
            [WeishauptCoordinator, PowerMap],
            float | None,
        ]
        | None
    ) = None


@dataclass(frozen=True, kw_only=True)
class NumberDescription:
    """Describe a Weishaupt number entity."""

    key: str
    report_name: str
    params: NumberParams
    entity_category: EntityCategory | None = None
    entity_registry_enabled_default: bool = True
    value_fn: Callable[[Weishaupt], float | None]
    set_value_fn: Callable[[Weishaupt, float], Awaitable[None]]
    min_value_fn: Callable[[Weishaupt], float | None] | None = None
    max_value_fn: Callable[[Weishaupt], float | None] | None = None


@dataclass(frozen=True, kw_only=True)
class SelectDescription:
    """Describe a Weishaupt select entity."""

    key: str
    report_name: str
    options: Mapping[int, str]
    entity_category: EntityCategory | None = None
    entity_registry_enabled_default: bool = True
    value_fn: Callable[[Weishaupt], int | None]
    set_value_fn: Callable[[Weishaupt, int], Awaitable[None]]


EntityDescription = SensorDescription | NumberDescription | SelectDescription
