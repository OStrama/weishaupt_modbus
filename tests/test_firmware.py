"""Model-specific version ranges and the verified WSB pump register layout."""

import pytest

from custom_components.weishaupt_modbus.firmware import (
    FirmwareRule,
    normalize_firmware,
    parse_firmware,
)
from custom_components.weishaupt_modbus.profiles import WSB_8, WSB_PUMP_RULE


@pytest.mark.parametrize(
    ("firmware", "expected"),
    [
        ("V5.2 R99", False),
        ("5.3", True),
        ("V5.3 R01", True),
        ("WWP-CPU COM V5.10 R02", True),
        ("6.0", True),
        ("unknown", False),
        ("V5.3 beta", False),
        ("V5.3 R", False),
        ("WWP-SG V5.3", False),
        ("5.3.1", False),
        ("", False),
        (None, False),
    ],
)
def test_model_and_minimum_version(firmware: str | None, expected: bool) -> None:
    """Exercise the WBB example from #213 without assigning it any registers."""
    rule = FirmwareRule(frozenset({"WBB 12", "WBB 20"}), minimum=(5, 3))
    assert rule.matches("WBB 12", firmware) is expected
    assert rule.matches("WBB 20", firmware) is expected
    assert not rule.matches(WSB_8, firmware)


def test_inclusive_limits() -> None:
    """Release limits include every revision. Revision limits need evidence."""
    models = frozenset({WSB_8})
    rule = FirmwareRule(models, minimum=(5, 2, 9), maximum=(5, 3, 10))
    assert not rule.matches(WSB_8, "5.2")
    assert not rule.matches(WSB_8, "5.2 R8")
    assert rule.matches(WSB_8, "V5.2 R09")
    assert rule.matches(WSB_8, "5.3 Rev. 10")
    assert not rule.matches(WSB_8, "5.3")
    assert not rule.matches(WSB_8, "5.3 R11")
    through = FirmwareRule(models, maximum=(5, 3))
    assert through.matches(WSB_8, "V5.3 R99")
    assert not through.matches(WSB_8, "V5.10")


def test_wsb_pump_rule() -> None:
    """Only the observed pair enables the WSB pump registers."""
    assert parse_firmware("5.2") != parse_firmware("5.2 R0")
    assert WSB_PUMP_RULE.matches(WSB_8, " wwp-cpu com v5.2 Rev. 14 ")
    assert not WSB_PUMP_RULE.matches("WSB 6-A-RME-AI", "V5.2 R14")
    for version in ("V5.2", "V5.2 R13", "V5.2 R15", "V5.3", "5.2 R14 test"):
        assert not WSB_PUMP_RULE.matches(WSB_8, version)


def test_normalize_firmware_edge_cases() -> None:
    """Handle None, unknown casing, partial versions and full revisions."""
    assert normalize_firmware(None) == ""
    assert normalize_firmware("  Unknown ") == "unknown"
    assert normalize_firmware(" V5.2 ") == "V5.2"
    assert normalize_firmware("5.2 R4") == "WWP-CPU COM V5.2 R04"
