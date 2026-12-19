"""The Update Coordinator for the ModbusItems."""

import asyncio
from datetime import timedelta
import logging
from typing import override

from modbus_connection.exceptions import ModbusError
from modbus_connection.model import UpdateReport

from custom_components.weishaupt_modbus.const import CONST
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .weishaupt_modbus_client.model.device import Weishaupt

_LOGGER = logging.getLogger(__name__)


def scan_interval(config_entry: ConfigEntry) -> timedelta:
    """Return the poll interval from entry options, or the default."""
    seconds = config_entry.options.get(
        CONST.OPTION_SCAN_INTERVAL,
        int(CONST.SCAN_INTERVAL.total_seconds()),
    )
    return timedelta(seconds=int(seconds))


class WeishauptCoordinator(DataUpdateCoordinator[UpdateReport]):
    """Coordinate updates for a Weishaupt device."""

    _failed: frozenset[str] = frozenset()

    def __init__(
        self,
        hass: HomeAssistant,
        device: Weishaupt,
        mcu_lock: asyncio.Lock,
        update_interval: timedelta = CONST.SCAN_INTERVAL,
    ) -> None:
        """Initialize the Weishaupt coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name="Weishaupt",
            update_interval=update_interval,
        )
        self.device = device
        self._mcu_lock = mcu_lock

    @override
    async def _async_update_data(self) -> UpdateReport:
        """Update the Weishaupt device."""
        try:
            async with self._mcu_lock:
                report = await self.device.async_update()
        except ModbusError as err:
            raise UpdateFailed(
                translation_domain=CONST.DOMAIN,
                translation_key="modbus_update_failed",
                translation_placeholders={"error": str(err)},
            ) from err

        if not report.updated and report.failed:
            errors = list(report.failed.values())
            raise UpdateFailed(
                translation_domain=CONST.DOMAIN,
                translation_key="all_reports_failed",
                translation_placeholders={"error": str(errors[0])},
            ) from ExceptionGroup("every sub-system failed", errors)

        newly_failed = sorted(report.failed.keys() - self._failed)
        if newly_failed:
            _LOGGER.warning(
                "Failed to update Weishaupt reports: %s",
                ", ".join(f"{name}: {report.failed[name]}" for name in newly_failed),
            )

        recovered = sorted(self._failed - report.failed.keys())
        if recovered:
            _LOGGER.info(
                "Recovered Weishaupt reports: %s",
                ", ".join(recovered),
            )

        self._failed = frozenset(report.failed)
        return report
