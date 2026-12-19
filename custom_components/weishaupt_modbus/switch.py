"""Switch."""

from typing import Any, override

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import STATE_OFF, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .configentry import MyConfigEntry
from .const import CONF, CONST

PARALLEL_UPDATES = 0

WRITE_ENABLE_KEY = "system_modbus_write_enabled"


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: MyConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the switch platform."""
    async_add_entities([WeishauptWriteEnableSwitch(config_entry)])


class WeishauptWriteEnableSwitch(RestoreEntity, SwitchEntity):
    """Enable or lock writing values to the heat pump via Modbus.

    While off, all number and select entities reject writes.
    """

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_translation_key = WRITE_ENABLE_KEY
    _attr_should_poll = False

    def __init__(self, config_entry: MyConfigEntry) -> None:
        """Initialize the switch."""
        self._config_entry = config_entry
        mac = config_entry.data[CONF.MAC]
        self._attr_unique_id = f"{mac}_{WRITE_ENABLE_KEY}"
        self._attr_device_info = DeviceInfo(
            identifiers={(CONST.DOMAIN, f"{mac}_system")},
        )

    @override
    async def async_added_to_hass(self) -> None:
        """Restore the last state; writes stay enabled unless switched off."""
        await super().async_added_to_hass()
        last_state = await self.async_get_last_state()
        self._config_entry.runtime_data.write_enabled = (
            last_state is None or last_state.state != STATE_OFF
        )

    @property
    @override
    def is_on(self) -> bool:
        """Return whether Modbus writes are enabled."""
        return self._config_entry.runtime_data.write_enabled

    @override
    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable Modbus writes."""
        self._config_entry.runtime_data.write_enabled = True
        self.async_write_ha_state()

    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Lock Modbus writes."""
        self._config_entry.runtime_data.write_enabled = False
        self.async_write_ha_state()
