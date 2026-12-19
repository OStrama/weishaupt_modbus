"""Description of a Weishaupt WebIf sensor."""

from dataclasses import dataclass

from weishaupt_webif_api import WebifConnection

from homeassistant.const import EntityCategory

from .params import SensorParams


@dataclass(frozen=True, kw_only=True)
class WebifSensorDescription:
    """Description of a Weishaupt WebIf sensor."""

    key: str
    report_name: str
    params: SensorParams
    entity_category: EntityCategory | None = None
    entity_registry_enabled_default: bool = True

    def value(self, api: WebifConnection) -> str | None:
        """Get the value of the sensor from the API."""
        return api.get_value(self.report_name, self.key)
