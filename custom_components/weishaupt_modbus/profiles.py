"""Model-specific operation maps and verified controller capabilities."""

from collections.abc import Mapping
from enum import Enum, auto
from typing import Any

from .const import CONF
from .firmware import FirmwareRule

UNKNOWN = "unknown"
AUTO = "auto"
WSB_8 = "WSB 8-A-RME-AI"
CPU_52_R14 = "WWP-CPU COM V5.2 R14"
WSB_PUMP_RULE = FirmwareRule(frozenset({WSB_8}), minimum=(5, 2, 14), maximum=(5, 2, 14))

# Match the full model. The outdoor unit designation alone is ambiguous.
# Keep the original WSB 8 and generic WBB files available as manual choices.
WSB_MODELS = {
    "WSB 6-A-RME-AI": "weishaupt_wsb6_kennfeld.json",
    WSB_8: "weishaupt_wsb8_armea_kennfeld.json",
    "WSB 10-A-RME-AI": None,
    "WSB 12-A-RMD-AI": "weishaupt_wsb12_kennfeld.json",
    "WSB 15-A-RMD-AI": "weishaupt_wsb15_armd_kennfeld.json",
    "WSB 18-A-RMD-AI": None,
}
WBB_MODELS = {
    "WBB 12": "weishaupt_wbb12_kennfeld.json",
    "WBB 20": "weishaupt_wbb20_kennfeld.json",
}
MODEL_CURVES = {**WSB_MODELS, **WBB_MODELS}


class PumpLayout(Enum):
    """Select the same register layout for probing, polling and HA entities."""

    STANDARD = auto()
    WSB_UNVERIFIED = auto()
    WSB_43103 = auto()


def pump_layout(data: Mapping[str, Any]) -> PumpLayout:
    """Keep existing entries on their original layout until explicitly configured."""
    model = data.get(CONF.MODEL, UNKNOWN)
    if WSB_PUMP_RULE.matches(model, data.get(CONF.FIRMWARE)):
        return PumpLayout.WSB_43103
    if model in WSB_MODELS:
        return PumpLayout.WSB_UNVERIFIED
    return PumpLayout.STANDARD


def kennfeld_file(data: Mapping[str, Any]) -> str | None:
    """Keep manual selections, including files saved by older versions."""
    choice = data.get(CONF.KENNFELD_FILE)
    if choice and choice != AUTO:
        return choice
    return MODEL_CURVES.get(data.get(CONF.MODEL, UNKNOWN))
