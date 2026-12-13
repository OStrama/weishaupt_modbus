"""The Update Coordinator for the ModbusItems."""

import asyncio
from datetime import timedelta
import logging
from typing import TYPE_CHECKING, override

from modbus_connection.exceptions import ModbusError

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .weishaupt_modbus_client.model.device import Weishaupt

_LOGGER = logging.getLogger(__name__)


if TYPE_CHECKING:
    from modbus_connection.model import UpdateReport
else:
    try:
        from modbus_connection.model import UpdateReport
    except ImportError:  # pragma: no cover
        from .weishaupt_modbus_client.model.modbus_connection_device import UpdateReport

        _LOGGER.debug("Using local Device/UpdateReport compatibility implementation")


class WeishauptCoordinator(DataUpdateCoordinator[UpdateReport]):
    """Coordinate updates for a Weishaupt device."""

    _failed: frozenset[str] = frozenset()

    def __init__(
        self,
        hass: HomeAssistant,
        device: Weishaupt,
        mcu_lock: asyncio.Lock,
    ) -> None:
        """Initialize the Weishaupt coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name="Weishaupt",
            update_interval=timedelta(seconds=10),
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
            raise UpdateFailed(str(err)) from err

        if not report.updated and report.failed:
            errors = list(report.failed.values())
            raise UpdateFailed(
                f"No Weishaupt report succeeded: {errors[0]}"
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
