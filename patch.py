#!/usr/bin/env python3
"""Patch config_flow.py: move _LOGGER after imports and normalize CONF.PORT to int."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

REPLACEMENTS: tuple[tuple[str, str, str], ...] = (
    (
        "move _LOGGER below imports (E402)",
        """\
_LOGGER = logging.getLogger(__name__)

from .const import CONF, CONST, MAC_PLACEHOLDER
from .firmware import normalize_firmware
from .kennfeld.kennfeld import get_filepath
from .profiles import AUTO, CPU_52_R14, MODEL_CURVES, UNKNOWN""",
        """\
from .const import CONF, CONST, MAC_PLACEHOLDER
from .firmware import normalize_firmware
from .kennfeld.kennfeld import get_filepath
from .profiles import AUTO, CPU_52_R14, MODEL_CURVES, UNKNOWN

_LOGGER = logging.getLogger(__name__)""",
    ),
    (
        "cast CONF.PORT to int in validate_input",
        """\
    validated_data = {
        CONF.HOST: host,
    }

    if CONF.FIRMWARE in data:
        validated_data[CONF.FIRMWARE] = (
            normalize_firmware(data[CONF.FIRMWARE]) or UNKNOWN
        )

    if validate_mac:
        mac = str(data.get(CONF.MAC, "")).strip()
        MacAddress()(mac)
        validated_data[CONF.MAC] = format_mac(mac)

    return validated_data""",
        """\
    validated_data: dict[str, Any] = {
        CONF.HOST: host,
    }

    if (raw_port := data.get(CONF.PORT)) is not None:
        validated_data[CONF.PORT] = int(raw_port)

    if CONF.FIRMWARE in data:
        validated_data[CONF.FIRMWARE] = (
            normalize_firmware(data[CONF.FIRMWARE]) or UNKNOWN
        )

    if validate_mac:
        mac = str(data.get(CONF.MAC, "")).strip()
        MacAddress()(mac)
        validated_data[CONF.MAC] = format_mac(mac)

    return validated_data""",
    ),
)


def resolve_config_flow(raw_path: Path) -> Path:
    """Locate config_flow.py from repo root, integration dir, or file path."""
    candidates = (
        raw_path,
        raw_path / "config_flow.py",
        raw_path / "custom_components" / "weishaupt_modbus" / "config_flow.py",
    )
    for candidate in candidates:
        if candidate.is_file() and candidate.name == "config_flow.py":
            return candidate
    raise FileNotFoundError(f"Could not find config_flow.py under {raw_path.resolve()}")


def main() -> int:
    """Apply patches to config_flow.py."""
    parser = argparse.ArgumentParser(description="Patch Weishaupt config_flow.py.")
    parser.add_argument(
        "path",
        nargs="?",
        default=Path(),
        type=Path,
        help="Repository root, integration directory, or config_flow.py (default: .)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview changes without modifying config_flow.py.",
    )
    args = parser.parse_args()

    try:
        target = resolve_config_flow(args.path)
    except FileNotFoundError as err:
        print(f"Error: {err}", file=sys.stderr)
        return 1

    content = target.read_text(encoding="utf-8")
    applied: list[str] = []

    for label, old, new in REPLACEMENTS:
        if new in content:
            continue
        count = content.count(old)
        if count != 1:
            print(
                f"Error [{label}]: expected 1 match in {target}, found {count}",
                file=sys.stderr,
            )
            return 1
        content = content.replace(old, new, 1)
        applied.append(label)

    if not applied:
        print(f"UNCHANGED {target}")
        return 0

    if args.dry_run:
        print(f"WOULD UPDATE {target}: {', '.join(applied)}")
    else:
        target.write_text(content, encoding="utf-8")
        print(f"UPDATED {target}: {', '.join(applied)}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
