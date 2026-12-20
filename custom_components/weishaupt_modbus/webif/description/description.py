"""Description of a Weishaupt WebIf sensor."""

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

    def value(self, page: dict[str, str]) -> float | str | None:
        """Validate each field before replacing a previously confirmed value."""
        raw = page.get(self.key)
        if raw is None or str(raw).strip() in ("", "--"):
            return None
        if (
            self.params.state_class is None
            and self.params.native_unit_of_measurement is None
        ):
            return raw
        try:
            number = float(str(raw).replace(",", "."))
        except ValueError:
            return None
        return number if isfinite(number) else None
