"""Tests for Weishaupt Modbus repair flows."""

from unittest.mock import MagicMock

import pytest

from custom_components.weishaupt_modbus.const import CONF
from custom_components.weishaupt_modbus.repairs import (
    MissingMacRepairFlow,
    async_create_fix_flow,
)
from homeassistant.data_entry_flow import FlowResultType


def _make_flow(
    entry: MagicMock | None,
    other_entries: list[MagicMock] | None = None,
) -> tuple[MissingMacRepairFlow, MagicMock]:
    """Create a repair flow bound to a mocked Home Assistant instance."""
    flow = MissingMacRepairFlow("entry-1")
    hass = MagicMock()
    hass.config_entries.async_get_entry.return_value = entry
    hass.config_entries.async_entries.return_value = [
        *([entry] if entry is not None else []),
        *(other_entries or []),
    ]
    flow.hass = hass
    return flow, hass


@pytest.mark.asyncio
async def test_async_create_fix_flow() -> None:
    """Create a MissingMacRepairFlow with and without entry data."""
    flow = await async_create_fix_flow(
        MagicMock(),
        "missing_mac_entry-1",
        {"entry_id": "entry-1"},
    )
    assert isinstance(flow, MissingMacRepairFlow)
    assert flow._entry_id == "entry-1"

    empty_flow = await async_create_fix_flow(
        MagicMock(),
        "missing_mac_unknown",
        None,
    )
    assert isinstance(empty_flow, MissingMacRepairFlow)
    assert empty_flow._entry_id == ""


@pytest.mark.asyncio
async def test_repair_aborts_when_entry_missing() -> None:
    """Abort if the config entry was removed before opening the repair."""
    flow, _ = _make_flow(None)
    result = await flow.async_step_init()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "entry_not_found"


@pytest.mark.asyncio
async def test_repair_shows_form() -> None:
    """Show the MAC address input form initially."""
    entry = MagicMock(entry_id="entry-1", title="Heat Pump", data={})
    flow, _ = _make_flow(entry)

    result = await flow.async_step_init()

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"
    assert result["errors"] == {}


@pytest.mark.asyncio
async def test_repair_invalid_mac() -> None:
    """Reject an invalid MAC address inline."""
    entry = MagicMock(entry_id="entry-1", title="Heat Pump", data={})
    flow, hass = _make_flow(entry)

    result = await flow.async_step_init({CONF.MAC: "not-a-mac"})

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF.MAC: "invalid_mac"}
    hass.config_entries.async_update_entry.assert_not_called()


@pytest.mark.asyncio
async def test_repair_duplicate_mac() -> None:
    """Reject a MAC address already used by another config entry."""
    entry = MagicMock(entry_id="entry-1", title="Heat Pump", unique_id=None, data={})
    other = MagicMock(entry_id="entry-2", unique_id="aa:bb:cc:dd:ee:ff")
    flow, hass = _make_flow(entry, [other])

    result = await flow.async_step_init({CONF.MAC: "AA:BB:CC:DD:EE:FF"})

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF.MAC: "already_configured"}
    hass.config_entries.async_update_entry.assert_not_called()


@pytest.mark.asyncio
async def test_repair_saves_mac_and_reloads() -> None:
    """Normalize the MAC address, update the entry, and schedule a reload."""
    entry = MagicMock(
        entry_id="entry-1",
        title="Heat Pump",
        unique_id=None,
        data={CONF.HOST: "192.168.1.100", CONF.MAC: "CHANGEME"},
    )
    flow, hass = _make_flow(entry)

    result = await flow.async_step_init({CONF.MAC: "AA:BB:CC:DD:EE:FF"})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    hass.config_entries.async_update_entry.assert_called_once_with(
        entry,
        data={CONF.HOST: "192.168.1.100", CONF.MAC: "aa:bb:cc:dd:ee:ff"},
        unique_id="aa:bb:cc:dd:ee:ff",
    )
    hass.config_entries.async_schedule_reload.assert_called_once_with("entry-1")
