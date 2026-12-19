"""Repairs flow for Weishaupt Modbus."""

from typing import Any

import probatio
from probatio.validators import MacAddress

from homeassistant.components.repairs import RepairsFlow, RepairsFlowResult
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import format_mac
from homeassistant.helpers.selector import TextSelector

from .const import CONF, CONST


class MissingMacRepairFlow(RepairsFlow):
    """Prompt the user for a missing heat pump MAC address."""

    def __init__(self, entry_id: str) -> None:
        """Initialize the repair flow."""
        self._entry_id = entry_id

    async def async_step_init(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> RepairsFlowResult:
        """Collect and save the heat pump MAC address."""
        entry = self.hass.config_entries.async_get_entry(self._entry_id)
        if entry is None:
            return self.async_abort(reason="entry_not_found")

        errors: dict[str, str] = {}
        if user_input is not None:
            raw_mac = str(user_input.get(CONF.MAC, "")).strip()
            try:
                MacAddress()(raw_mac)
            except probatio.MacAddressInvalid:
                errors[CONF.MAC] = "invalid_mac"
            else:
                mac = format_mac(raw_mac)
                if any(
                    other.entry_id != entry.entry_id and other.unique_id == mac
                    for other in self.hass.config_entries.async_entries(CONST.DOMAIN)
                ):
                    errors[CONF.MAC] = "already_configured"
                else:
                    self.hass.config_entries.async_update_entry(
                        entry,
                        data={**entry.data, CONF.MAC: mac},
                        unique_id=mac,
                    )
                    self.hass.config_entries.async_schedule_reload(entry.entry_id)
                    return self.async_create_entry(title="", data={})

        return self.async_show_form(
            step_id="init",
            data_schema=probatio.Schema({probatio.Required(CONF.MAC): TextSelector()}),
            errors=errors,
            description_placeholders={"title": entry.title},
        )


async def async_create_fix_flow(
    hass: HomeAssistant,
    issue_id: str,
    data: dict[str, str | int | float | None] | None,
) -> RepairsFlow:
    """Create a fix flow for a missing MAC address."""
    raw_entry_id = data.get("entry_id") if data else None
    entry_id = raw_entry_id if isinstance(raw_entry_id, str) else ""
    return MissingMacRepairFlow(entry_id)
