"""Description of Weishaupt WebIf secondary heat source sensors."""

from homeassistant.const import EntityCategory

from .description import WebifSensorDescription
from .params import PARAMS_HOURS, PARAMS_INTEGER, PARAMS_TEXT

WEBIF_SECONDARY_HEAT_SOURCE: list[WebifSensorDescription] = [
    WebifSensorDescription(
        key="status",
        entity_category=EntityCategory.DIAGNOSTIC,
        report_name="electric_heater",
        params=PARAMS_TEXT,
    ),
    WebifSensorDescription(
        key="electric_heater_1_status",
        entity_category=EntityCategory.DIAGNOSTIC,
        report_name="electric_heater",
        params=PARAMS_TEXT,
    ),
    WebifSensorDescription(
        key="electric_heater_2_status",
        entity_category=EntityCategory.DIAGNOSTIC,
        report_name="electric_heater",
        params=PARAMS_TEXT,
    ),
    WebifSensorDescription(
        key="electric_heater_1_operating_hours",
        entity_category=EntityCategory.DIAGNOSTIC,
        report_name="electric_heater",
        params=PARAMS_HOURS,
    ),
    WebifSensorDescription(
        key="electric_heater_2_operating_hours",
        entity_category=EntityCategory.DIAGNOSTIC,
        report_name="electric_heater",
        params=PARAMS_HOURS,
    ),
    WebifSensorDescription(
        key="electric_heater_1_switching_cycles",
        entity_category=EntityCategory.DIAGNOSTIC,
        report_name="electric_heater",
        params=PARAMS_INTEGER,
    ),
    WebifSensorDescription(
        key="electric_heater_2_switching_cycles",
        entity_category=EntityCategory.DIAGNOSTIC,
        report_name="electric_heater",
        params=PARAMS_INTEGER,
    ),
]
