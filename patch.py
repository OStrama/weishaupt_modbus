#!/usr/bin/env python3
"""Patch async_step_webif reconfigure handling in config_flow.py."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

OLD_BLOCK = """\
            # If we are in a reconfigure flow, finalize the updates
            if self._reconfigure_entry:
                return self.async_update_and_abort(
                    entry=self._reconfigure_entry,
                    data_updates=self._stored_data,
                )"""

NEW_BLOCK = """\
            # If we are in a reconfigure flow, finalize the updates
            if self._reconfigure_entry:
                return self.async_update_and_abort(
                    entry=self._reconfigure_entry,
                    title=self._stored_data[CONF.HOST],
                    data_updates=self._stored_data,
                    unique_id=self._stored_data.get(CONF.MAC)
                    or self._reconfigure_entry.unique_id,
                )"""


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
    """Apply the patch to config_flow.py."""
    parser = argparse.ArgumentParser(
        description="Patch async_step_webif reconfigure title/unique_id updates."
    )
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

    if NEW_BLOCK in content:
        print(f"UNCHANGED {target}")
        return 0

    count = content.count(OLD_BLOCK)
    if count != 1:
        print(
            f"Error: expected 1 occurrence of target block in {target}, found {count}",
            file=sys.stderr,
        )
        return 1

    updated = content.replace(OLD_BLOCK, NEW_BLOCK, 1)

    if args.dry_run:
        print(f"WOULD UPDATE {target}")
    else:
        target.write_text(updated, encoding="utf-8")
        print(f"UPDATED {target}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
