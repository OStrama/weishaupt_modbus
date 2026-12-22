"""WebIF update coordinator."""

import asyncio
from collections.abc import Mapping
from datetime import timedelta
import logging
from typing import override

from weishaupt_webif_api import WebifConnection, WeishauptWebifError

from custom_components.weishaupt_modbus.const import CONF, CONST
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .description.all import get_webif_entities

_LOGGER = logging.getLogger(__name__)

type WebifReadings = dict[tuple[str, str], float | str]


class WeishauptWebifCoordinator(
    DataUpdateCoordinator[WebifReadings],
):
    """Coordinator for Weishaupt WebIF."""

    def __init__(
        self,
        hass: HomeAssistant,
        api: WebifConnection,
        entry: config_entries.ConfigEntry,
        mcu_lock: asyncio.Lock,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass=hass,
            logger=_LOGGER,
            name="Weishaupt WebIF",
            update_interval=timedelta(seconds=10),
            always_update=True,
            config_entry=entry,
        )

        self.api = api
        self.entry = entry
        self._mcu_lock = mcu_lock

        self.data: WebifReadings = {}
        self._fields = get_webif_entities(entry)
        self.updated_categories: set[str] = set()
        self._category_queue: list[str] = []

    def _clear_category(self, category: str) -> bool:
        """Mark one category unavailable without disturbing other categories."""
        had_category = category in self.updated_categories
        self.updated_categories.discard(category)
        keys = [k for k in self.data if k[0] == category]
        for key in keys:
            del self.data[key]
        return had_category or bool(keys)

    def _record_page(
        self,
        category: str,
        page: Mapping[str, str | None] | None,
    ) -> None:
        """Store validated values from the current page for one category."""
        self._clear_category(category)
        if not page:
            return
        for field in self._fields:
            if field.report_name != category:
                continue
            if (value := field.value(page)) is not None:
                self.data[category, field.key] = value
                self.updated_categories.add(category)

    @override
    async def _async_update_data(self) -> WebifReadings:
        """Fetch data from the WebIF endpoint."""
        active_categories = self._get_categories()

        if not active_categories:
            return self.data

        self._category_queue = [
            category
            for category in self._category_queue
            if category in active_categories
        ]

        if not self._category_queue:
            self._category_queue = list(active_categories)

        mock = self.entry.data.get(CONF.CB_WEBIF_MOCKUP_DATA, False)
        raw_delay = getattr(self.api, "request_delay", 5.0)
        delay = float(raw_delay) if isinstance(raw_delay, (int, float)) else 5.0
        raw_cooldown = getattr(self.api, "cooldown_remaining", 0.0)
        cooldown = (
            float(raw_cooldown) if isinstance(raw_cooldown, (int, float)) else 0.0
        )
        # Let Modbus use the controller while WebIF is already cooling down.
        # Keep the category queued if this refresh is cancelled while waiting.
        if not mock and cooldown > 0:
            await asyncio.sleep(cooldown)

        category_to_poll = self._category_queue[0]
        try:
            async with self._mcu_lock:
                self._category_queue.pop(0)
                async with asyncio.timeout(delay + 15.0):
                    _LOGGER.debug(
                        "Round-robin: polling WebIF category '%s'",
                        category_to_poll,
                    )

                    if mock:
                        result = await self.api.update_all_mock([category_to_poll])
                    else:
                        result = await self.api.update_all([category_to_poll])

                    self._record_page(category_to_poll, result.get(category_to_poll))
                    return self.data

        except (TimeoutError, WeishauptWebifError) as err:
            cleared = self._clear_category(category_to_poll)
            # HA skips listeners on consecutive failures; notify when a second
            # failure affects a different round-robin category.
            if not self.last_update_success and cleared:
                self.async_update_listeners()
            if isinstance(err, WeishauptWebifError):
                raise UpdateFailed(
                    translation_domain=CONST.DOMAIN,
                    translation_key="webif_update_failed",
                    translation_placeholders={"error": str(err)},
                ) from err
            raise UpdateFailed(
                translation_domain=CONST.DOMAIN,
                translation_key="webif_timeout",
                translation_placeholders={"category": category_to_poll},
            ) from err

    def _get_categories(self) -> list[str]:
        """Return the configured WebIF categories."""
        categories = []
        if self.entry.data.get(CONF.CB_WEBIF_HK1):
            categories.append("heating_circuit")

        if self.entry.data.get(CONF.CB_WEBIF_HK2):
            categories.append("heating_circuit2")

        if self.entry.data.get(CONF.CB_WEBIF_HK3):
            categories.append("heating_circuit3")

        if self.entry.data.get(CONF.CB_WEBIF_HK4):
            categories.append("heating_circuit4")

        if self.entry.data.get(CONF.CB_WEBIF_HK5):
            categories.append("heating_circuit5")

        if self.entry.data.get(CONF.CB_WEBIF_WP):
            categories.append("heat_pump")
        if self.entry.data.get(CONF.CB_WEBIF_2WEZ):
            categories.append("electric_heater")
        if self.entry.data.get(CONF.CB_WEBIF_SATISTICS):
            categories.append("statistics")
        return categories
