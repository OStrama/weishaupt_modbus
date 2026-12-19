#!/usr/bin/env python3
"""Patch missing translation keys in de.json, en.json, and nl.json."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

TRANSLATIONS: dict[str, dict[str, Any]] = {
    "de.json": {
        "reconfigure_mac": "MAC-Adresse",
        "heat_pump_power_consumption": {"name": "Leistungsaufnahme"},
    },
    "en.json": {
        "reconfigure_mac": "MAC address",
        "heat_pump_power_consumption": {"name": "Power consumption"},
    },
    "nl.json": {
        "reconfigure_mac": "MAC-adres",
        "heat_pump_power_consumption": {"name": "Opgenomen vermogen"},
    },
}


def resolve_translations_dir(raw_path: Path) -> Path:
    """Locate the translations directory from the repo root or integration dir."""
    candidates = (
        raw_path,
        raw_path / "translations",
        raw_path / "custom_components" / "weishaupt_modbus" / "translations",
    )
    for candidate in candidates:
        if (candidate / "de.json").is_file():
            return candidate
    raise FileNotFoundError(
        f"Could not find translations/de.json under {raw_path.resolve()}"
    )


def patch_file(
    path: Path,
    patch_data: dict[str, Any],
    *,
    dry_run: bool,
) -> bool:
    """Add missing keys to a single translation JSON file."""
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    changes: list[str] = []

    reconfigure_data = (
        data.setdefault("config", {})
        .setdefault("step", {})
        .setdefault("reconfigure", {})
        .setdefault("data", {})
    )
    if "mac" not in reconfigure_data:
        reconfigure_data["mac"] = patch_data["reconfigure_mac"]
        changes.append("config.step.reconfigure.data.mac")

    sensor_entities = data.setdefault("entity", {}).setdefault("sensor", {})
    if "heat_pump_power_consumption" not in sensor_entities:
        sensor_entities["heat_pump_power_consumption"] = patch_data[
            "heat_pump_power_consumption"
        ]
        changes.append("entity.sensor.heat_pump_power_consumption")

    if not changes:
        print(f"UNCHANGED {path}")
        return False

    rendered = json.dumps(data, indent=4, ensure_ascii=False) + "\n"
    if dry_run:
        print(f"WOULD UPDATE {path}: {', '.join(changes)}")
    else:
        path.write_text(rendered, encoding="utf-8")
        print(f"UPDATED {path}: {', '.join(changes)}")
    return True


def main() -> int:
    """Run the translation patch."""
    parser = argparse.ArgumentParser(
        description="Add missing Weishaupt Modbus translation keys."
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=Path(),
        type=Path,
        help="Repository root, integration directory, or translations directory (default: .)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview changes without modifying files.",
    )
    args = parser.parse_args()

    try:
        translations_dir = resolve_translations_dir(args.path)
    except FileNotFoundError as err:
        print(f"Error: {err}", file=sys.stderr)
        return 1

    for filename, patch_data in TRANSLATIONS.items():
        file_path = translations_dir / filename
        if not file_path.is_file():
            print(f"Error: missing translation file: {file_path}", file=sys.stderr)
            return 1
        patch_file(file_path, patch_data, dry_run=args.dry_run)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
