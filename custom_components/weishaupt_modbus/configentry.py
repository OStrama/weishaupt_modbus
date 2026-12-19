"""my config entry."""

from __future__ import annotations  # noqa: TID251

import asyncio
from dataclasses import dataclass
from typing import TYPE_CHECKING

from weishaupt_webif_api import WebifConnection

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .modbus.coordinator import WeishauptCoordinator
from .webif.coordinator import WeishauptWebifCoordinator

if TYPE_CHECKING:
    from .kennfeld.kennfeld import PowerMap


@dataclass
class MyData:
    """My config data."""

    config_dir: str
    hass: HomeAssistant
    powermap: PowerMap | None
    mcu_lock: asyncio.Lock
    weishaupt_coordinator: WeishauptCoordinator
    webif_api: WebifConnection | None = None
    webif_coordinator: WeishauptWebifCoordinator | None = None
    # Modbus writes are only allowed while the write-enable switch is on.
    # Enabled by default so existing installations keep working.
    write_enabled: bool = True


type MyConfigEntry = ConfigEntry[MyData]
