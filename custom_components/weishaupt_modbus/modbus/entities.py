"""Entity classes used in this integration."""

from enum import IntEnum
from typing import override

from modbus_connection.exceptions import ModbusError

from custom_components.weishaupt_modbus.configentry import MyConfigEntry
from custom_components.weishaupt_modbus.const import CONF, CONST
from custom_components.weishaupt_modbus.profiles import UNKNOWN, kennfeld_file
from homeassistant.components.number import NumberEntity
from homeassistant.components.select import SelectEntity
from homeassistant.components.sensor import SensorEntity
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import WeishauptCoordinator
from .descriptions.description import (
    EntityDescription,
    NumberDescription,
    SelectDescription,
    SensorDescription,
)


class WeishauptEntity(CoordinatorEntity[WeishauptCoordinator]):
    """Base entity for Weishaupt devices."""

    description: EntityDescription
    _component_suffix: str

    def __init__(
        self,
        coordinator: WeishauptCoordinator,
        description: EntityDescription,
        config_entry: MyConfigEntry,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)

        self.description = description
        self._mac = config_entry.data[CONF.MAC]
        model = config_entry.data.get(CONF.MODEL)
        self._model = (
            model if isinstance(model, str) and model and model != UNKNOWN else None
        )
        firmware = config_entry.data.get(CONF.FIRMWARE)
        self._firmware = (
            firmware
            if isinstance(firmware, str) and firmware and firmware != UNKNOWN
            else None
        )
        self._weishaupt_config_entry = config_entry

        self._attr_has_entity_name = True
        self._attr_unique_id = (
            f"{self._mac}_{description.report_name}_{description.key}"
        )
        self._attr_translation_key = f"{description.report_name}_{description.key}"
        self._attr_entity_category = description.entity_category
        self._attr_entity_registry_enabled_default = (
            description.entity_registry_enabled_default
        )

    @property
    @override
    def available(self) -> bool:
        """Return whether the entity is available."""
        component_name = f"{self.description.report_name}_{self._component_suffix}"
        if isinstance(self.description, SensorDescription):
            component_name = self.description.update_report or component_name
        return super().available and component_name in self.coordinator.data.updated

    @property
    @override
    def device_info(self) -> DeviceInfo:
        """Return device info."""
        report_name = self.description.report_name

        return DeviceInfo(
            identifiers={
                (CONST.DOMAIN, f"{self._mac}_{report_name}"),
            },
            translation_key=f"dev_{report_name}",
            sw_version=self._firmware,
            model=self._model,
            manufacturer="Weishaupt",
        )

    def _ensure_write_enabled(self) -> None:
        """Raise if Modbus writes are not enabled via the write-enable switch."""
        if self._weishaupt_config_entry.runtime_data.write_enabled is not True:
            raise ServiceValidationError(
                translation_domain=CONST.DOMAIN,
                translation_key="write_disabled",
            )


class WeishauptSensor(WeishauptEntity, SensorEntity):
    """Representation of a Weishaupt sensor."""

    description: SensorDescription
    _component_suffix = "input"

    def __init__(
        self,
        coordinator: WeishauptCoordinator,
        description: SensorDescription,
        config_entry: MyConfigEntry,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, description, config_entry)

        self._attr_device_class = description.params.device_class
        self._attr_state_class = description.params.state_class
        self._attr_native_unit_of_measurement = (
            description.params.native_unit_of_measurement
        )
        self._attr_suggested_display_precision = (
            description.params.suggested_display_precision
        )

        self._enum_options: frozenset[str] | None = None
        if description.options is not None:
            options = [
                f"{description.report_name}_{description.key}_{int(option)}"
                for option in description.options
            ]
            self._attr_options = options
            self._enum_options = frozenset(options)

        if description.key == "thermal_power":
            self._attr_extra_state_attributes = {
                "kennfeld_file": kennfeld_file(config_entry.data)
            }

    @property
    @override
    def available(self) -> bool:
        """Keep estimates unavailable until both input reports and the map are ready."""
        if not super().available:
            return False
        if self.description.calculated_value_fn is None:
            return True
        return (
            "system_input" in self.coordinator.data.updated
            and self.native_value is not None
        )

    @property
    @override
    def native_value(self) -> float | str | None:
        """Return the sensor value."""
        value: float | str | None

        if self.description.calculated_value_fn is not None:
            powermap = self._weishaupt_config_entry.runtime_data.powermap
            if powermap is None:
                return None
            value = self.description.calculated_value_fn(
                self.coordinator,
                powermap,
            )
        else:
            value = self.description.value_fn(self.coordinator.device)

        if value is None:
            return None

        if self.description.params.is_enum:
            raw_value = value.value if isinstance(value, IntEnum) else value
            formatted = (
                f"{self.description.report_name}_{self.description.key}_{raw_value}"
            )
            if self._enum_options is not None and formatted not in self._enum_options:
                return None
            return formatted

        return value


class WeishauptNumber(WeishauptEntity, NumberEntity):
    """Representation of a Weishaupt number."""

    description: NumberDescription
    _component_suffix = "config"

    def __init__(
        self,
        coordinator: WeishauptCoordinator,
        description: NumberDescription,
        config_entry: MyConfigEntry,
    ) -> None:
        """Initialize the number."""
        super().__init__(coordinator, description, config_entry)

        self._attr_device_class = description.params.device_class
        self._attr_native_unit_of_measurement = (
            description.params.native_unit_of_measurement
        )
        self._attr_native_min_value = description.params.native_min_value
        self._attr_native_max_value = description.params.native_max_value
        self._attr_native_step = description.params.native_step
        self._attr_mode = description.params.mode

    @property
    @override
    def native_value(self) -> float | None:
        """Return the current value."""
        return self.description.value_fn(self.coordinator.device)

    @property
    @override
    def native_min_value(self) -> float:
        """Return the minimum value (dynamically bounded if configured)."""
        if self.description.min_value_fn is not None:
            dynamic_min = self.description.min_value_fn(self.coordinator.device)
            if dynamic_min is not None:
                return dynamic_min
        return self._attr_native_min_value

    @property
    @override
    def native_max_value(self) -> float:
        """Return the maximum value (dynamically bounded if configured)."""
        if self.description.max_value_fn is not None:
            dynamic_max = self.description.max_value_fn(self.coordinator.device)
            if dynamic_max is not None:
                return dynamic_max
        return self._attr_native_max_value

    @override
    async def async_set_native_value(self, value: float) -> None:
        """Set the value."""
        self._ensure_write_enabled()
        try:
            await self.description.set_value_fn(
                self.coordinator.device,
                value,
            )
        except (ModbusError, AttributeError, ValueError) as err:
            raise HomeAssistantError(
                translation_domain=CONST.DOMAIN,
                translation_key="write_failed",
                translation_placeholders={
                    "target": f"{self.description.report_name}.{self.description.key}",
                    "error": str(err),
                },
            ) from err
        await self.coordinator.async_request_refresh()


class WeishauptSelect(WeishauptEntity, SelectEntity):
    """Representation of a Weishaupt select."""

    description: SelectDescription
    _component_suffix = "config"

    def __init__(
        self,
        coordinator: WeishauptCoordinator,
        description: SelectDescription,
        config_entry: MyConfigEntry,
    ) -> None:
        """Initialize the select."""
        super().__init__(coordinator, description, config_entry)

        self._value_to_option: dict[int, str] = {
            int(value): option for value, option in description.options.items()
        }
        self._option_to_value: dict[str, int] = {
            option: int(value) for value, option in description.options.items()
        }
        self._attr_options = list(description.options.values())

    @property
    @override
    def current_option(self) -> str | None:
        """Return the current option."""
        value = self.description.value_fn(self.coordinator.device)

        if value is None:
            return None

        return self._value_to_option.get(int(value))

    @override
    async def async_select_option(self, option: str) -> None:
        """Set the selected option."""
        self._ensure_write_enabled()
        value = self._option_to_value[option]
        try:
            await self.description.set_value_fn(
                self.coordinator.device,
                value,
            )
        except (ModbusError, AttributeError, ValueError) as err:
            raise HomeAssistantError(
                translation_domain=CONST.DOMAIN,
                translation_key="write_failed",
                translation_placeholders={
                    "target": f"{self.description.report_name}.{self.description.key}",
                    "error": str(err),
                },
            ) from err
        await self.coordinator.async_request_refresh()
