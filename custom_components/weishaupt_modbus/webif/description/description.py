"""Description of a Weishaupt WebIf sensor."""

from collections.abc import Mapping
from dataclasses import dataclass
from math import isfinite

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

    def value(self, page: Mapping[str, str | None]) -> float | str | None:
        """Validate and parse a field value from the current WebIF page."""
        raw = page.get(self.key)
        if raw is None:
            return None
        cleaned = str(raw).strip()
        if cleaned in ("", "--"):
            return None
        if self.params.is_enum or (
            self.params.state_class is None
            and self.params.native_unit_of_measurement is None
        ):
            return cleaned
        try:
            number = float(cleaned.replace(",", "."))
        except ValueError:
            return None
        return number if isfinite(number) else None
