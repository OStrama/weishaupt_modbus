"""WebIF update coordinator."""

import asyncio
from dataclasses import dataclass
from datetime import timedelta
import logging
from typing import override

from weishaupt_webif_api import WeishauptWebifError

from custom_components.weishaupt_modbus.const import CONF, CONST
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .connection import PollingWebifConnection
from .description.all import get_webif_entities

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class Reading:
    """One confirmed field and its reception time."""

    value: float | str
    verified_at: str


type Readings = dict[tuple[str, str], Reading]


class WeishauptWebifCoordinator(
    DataUpdateCoordinator[Readings],
):
    """Coordinator for Weishaupt WebIF."""

    def __init__(
        self,
        hass: HomeAssistant,
        api: PollingWebifConnection,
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

        self.data: Readings = {}
        self._fields = get_webif_entities(entry)
        self.fresh_keys: dict[str, set[str]] = {}
        self.updated_categories: set[str] = set()
        self._category_queue: list[str] = []

    @override
    async def _async_update_data(self) -> Readings:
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

        category_to_poll = self._category_queue.pop(0)

        # Only this category is due. Leave other categories untouched.
        self.updated_categories.discard(category_to_poll)
        self.fresh_keys[category_to_poll] = set()
        delay = getattr(self.api, "request_delay", 5.0)
        timeout_budget = delay + 15.0

        try:
            async with self._mcu_lock:
                async with asyncio.timeout(timeout_budget):
                    _LOGGER.debug(
                        "Round-robin: polling WebIF category '%s'",
                        category_to_poll,
                    )

                    if self.entry.data.get(
                        CONF.CB_WEBIF_MOCKUP_DATA,
                        False,
                    ):
                        result = await self.api.update_all_mock([category_to_poll])
                    else:
                        result = await self.api.update_all([category_to_poll])

                    self._record_page(category_to_poll, result.get(category_to_poll))
                    return self.data

        except (TimeoutError, WeishauptWebifError) as err:
            # HA skips listeners on consecutive failures. In round-robin mode
            # a second timeout can affect a different set of entities.
            if not self.last_update_success and self.data:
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

    def _record_page(self, category: str, page: dict[str, str] | None) -> None:
        """Refresh only fields present in the current page, including zero."""
        if not page:
            return
        received_at = dt_util.utcnow().isoformat()
        for field in self._fields:
            if field.report_name != category:
                continue
            if (value := field.value(page)) is not None:
                self.data[category, field.key] = Reading(value, received_at)
                self.fresh_keys[category].add(field.key)
                self.updated_categories.add(category)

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
