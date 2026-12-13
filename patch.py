#!/usr/bin/env python3
"""Fix the 3 final edge cases: migration dict collision, probatio in manifest.json, and unsigned pv_setpoint."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CC_DIR = ROOT / "custom_components" / "weishaupt_modbus"


def fix_migration_collision() -> None:
    """1. Ensure WebIF migrations in migrate_helpers.py do not overwrite Modbus item names."""
    path = CC_DIR / "migrate_helpers.py"
    content = path.read_text(encoding="utf-8")

    # In v1, old_unique_id for Modbus items used item.name (e.g. "Betrieb").
    # Guard unique_id_migrations so a later duplicate name never overwrites an existing Modbus mapping.
    old_loop = """    for migration in MIGRATION:
        old_uid = old_unique_id(postfix, prefix, migration.name)
        new_uid = new_unique_id(migration.new_key, mac)
        unique_id_migrations[old_uid] = new_uid"""

    new_loop = """    for migration in MIGRATION:
        old_uid = old_unique_id(postfix, prefix, migration.name)
        new_uid = new_unique_id(migration.new_key, mac)
        unique_id_migrations.setdefault(old_uid, new_uid)"""

    if old_loop in content:
        content = content.replace(old_loop, new_loop, 1)
        path.write_text(content, encoding="utf-8")
        print(f"Updated {path.relative_to(ROOT)}")


def fix_manifest_probatio() -> None:
    """2. Add probatio to manifest.json requirements if not already present."""
    path = CC_DIR / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    reqs: list[str] = manifest.get("requirements", [])
    if not any(r.startswith("probatio") for r in reqs):
        reqs.append("probatio>=0.1.2")
        manifest["requirements"] = reqs
        path.write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"Updated {path.relative_to(ROOT)}")


def fix_pv_setpoint_unsigned() -> None:
    """3. Make pv_setpoint (40002) unsigned (0..65535 W) in model/system.py."""
    path = CC_DIR / "modbus" / "weishaupt_modbus_client" / "model" / "system.py"
    content = path.read_text(encoding="utf-8")
    old_line = '    pv_setpoint = integer(40002, unit="W", writable=True)'
    new_line = '    pv_setpoint = integer(40002, signed=False, unit="W", writable=True)'
    if old_line in content:
        content = content.replace(old_line, new_line, 1)
        path.write_text(content, encoding="utf-8")
        print(f"Updated {path.relative_to(ROOT)}")


if __name__ == "__main__":
    fix_migration_collision()
    fix_manifest_probatio()
    fix_pv_setpoint_unsigned()
    print("\nFinal 3 edge cases fixed! Run `pytest` to verify all tests pass.")
