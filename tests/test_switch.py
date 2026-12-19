"""Tests for the Modbus write-enable switch."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.weishaupt_modbus.const import CONF, CONST
from custom_components.weishaupt_modbus.switch import (
    WeishauptWriteEnableSwitch,
    async_setup_entry,
)
from homeassistant.const import STATE_OFF, STATE_ON, EntityCategory


def create_switch(write_enabled: bool = False) -> WeishauptWriteEnableSwitch:
    """Create the switch with a mocked config entry."""
    config_entry = MagicMock()
    config_entry.data = {CONF.MAC: "AA:BB:CC:DD:EE:FF"}
    config_entry.runtime_data.write_enabled = write_enabled
    return WeishauptWriteEnableSwitch(config_entry)


@pytest.mark.asyncio
async def test_switch_setup_adds_one_entity() -> None:
    """Test the platform adds exactly the write-enable switch."""
    config_entry = MagicMock()
    config_entry.data = {CONF.MAC: "AA:BB:CC:DD:EE:FF"}
    add_entities = MagicMock()

    await async_setup_entry(MagicMock(), config_entry, add_entities)

    (entities,), _ = add_entities.call_args
    assert len(entities) == 1
    assert isinstance(entities[0], WeishauptWriteEnableSwitch)


def test_switch_attributes() -> None:
    """Test unique id, category and device assignment."""
    switch = create_switch()

    assert switch.unique_id == "AA:BB:CC:DD:EE:FF_system_modbus_write_enabled"
    assert switch.translation_key == "system_modbus_write_enabled"
    assert switch.entity_category == EntityCategory.CONFIG
    assert switch.device_info is not None
    assert switch.device_info["identifiers"] == {
        (CONST.DOMAIN, "AA:BB:CC:DD:EE:FF_system")
    }


@pytest.mark.asyncio
async def test_switch_turn_on_off_toggles_write_flag() -> None:
    """Test that turning the switch on/off updates the shared write flag."""
    switch = create_switch()
    runtime_data = switch._config_entry.runtime_data

    def is_on() -> bool | None:
        return switch.is_on

    def write_enabled() -> bool:
        return bool(runtime_data.write_enabled)

    with patch.object(switch, "async_write_ha_state") as mock_write_ha_state:
        assert is_on() is False

        await switch.async_turn_on()
        assert write_enabled() is True
        assert is_on() is True

        await switch.async_turn_off()
        assert write_enabled() is False
        assert is_on() is False
        assert mock_write_ha_state.call_count == 2


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("last_state", "expected"),
    [
        (None, True),
        (SimpleNamespace(state=STATE_OFF), False),
        (SimpleNamespace(state=STATE_ON), True),
    ],
)
async def test_switch_restores_last_state(
    last_state: SimpleNamespace | None, expected: bool
) -> None:
    """Test restore on startup; without a stored state writes stay enabled."""
    switch = create_switch(write_enabled=not expected)

    with (
        patch(
            "homeassistant.helpers.restore_state.RestoreEntity.async_added_to_hass",
            AsyncMock(),
        ),
        patch.object(
            switch, "async_get_last_state", AsyncMock(return_value=last_state)
        ),
    ):
        await switch.async_added_to_hass()

    assert switch._config_entry.runtime_data.write_enabled is expected
