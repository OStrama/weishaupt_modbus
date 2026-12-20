"""Entities for Weishaupt WebIF sensors."""

from typing import override

from custom_components.weishaupt_modbus.configentry import MyConfigEntry
from custom_components.weishaupt_modbus.const import CONF, CONST
from custom_components.weishaupt_modbus.profiles import UNKNOWN
from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import WeishauptWebifCoordinator
from .description.description import WebifSensorDescription


class WebifSensor(CoordinatorEntity[WeishauptWebifCoordinator], SensorEntity):
    """Representation of a Weishaupt WebIF sensor."""

    description: WebifSensorDescription

    def __init__(
        self,
        coordinator: WeishauptWebifCoordinator,
        description: WebifSensorDescription,
        config_entry: MyConfigEntry,
    ) -> None:
        """Initialize the sensor."""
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

        self._attr_has_entity_name = True
        self._attr_unique_id = (
            f"{self._mac}_webif_{description.report_name}_{description.key}"
        )
        self._attr_translation_key = (
            f"webif_{description.report_name}_{description.key}"
        )
        self._attr_entity_category = description.entity_category
        self._attr_entity_registry_enabled_default = (
            description.entity_registry_enabled_default
        )

        self._attr_device_class = description.params.device_class
        self._attr_state_class = description.params.state_class
        self._attr_native_unit_of_measurement = (
            description.params.native_unit_of_measurement
        )
        self._attr_suggested_display_precision = (
            description.params.suggested_display_precision
        )

    @property
    @override
    def available(self) -> bool:
        """Keep unrelated categories available when another category fails."""
        return (
            self.description.report_name,
            self.description.key,
        ) in self.coordinator.data

    @property
    @override
    def native_value(self) -> float | str | None:
        """Return the validated sensor value from the latest poll."""
        value = self.coordinator.data.get(
            (self.description.report_name, self.description.key)
        )

        if value is None:
            return None

        if self.description.params.is_enum:
            return f"{self.description.report_name}_{self.description.key}_{value}"

        return value

    @override
    @property
    def device_info(self) -> DeviceInfo:
        """Return device info."""
        report_name = self.description.report_name

        return DeviceInfo(
            identifiers={
                (CONST.DOMAIN, f"{self._mac}_webif_{report_name}"),
            },
            translation_key=f"dev_webif_{report_name}",
            sw_version=self._firmware,
            model=self._model,
            manufacturer="Weishaupt",
        )
