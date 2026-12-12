"""Test that all translation files have the same keys as de.json."""

import json
from pathlib import Path
from typing import Any

TRANSLATION_DIR = (
    Path(__file__).parents[1]
    / "custom_components"
    / "weishaupt_modbus"
    / "translations"
)
MASTER = TRANSLATION_DIR / "de.json"
MASTER = TRANSLATION_DIR / "de.json"


def get_keys(data: dict[str, Any], prefix: str = "") -> set[str]:
    """Return all nested keys as dot-separated paths."""
    keys: set[str] = set()

    for key, value in data.items():
        path = f"{prefix}.{key}" if prefix else key
        keys.add(path)

        if isinstance(value, dict):
            keys.update(get_keys(value, path))

    return keys


def load_keys(path: Path) -> set[str]:
    """Load translation keys from a JSON file."""
    with path.open(encoding="utf-8") as file:
        return get_keys(json.load(file))


def test_translation_keys_match_german() -> None:
    """Check that English and Dutch have exactly the German translation keys."""
    master_keys = load_keys(MASTER)

    for filename in ("en.json", "nl.json"):
        keys = load_keys(TRANSLATION_DIR / filename)

        missing = master_keys - keys
        extra = keys - master_keys

        assert not missing, f"{filename} is missing translation keys:\n" + "\n".join(
            f"  {key}" for key in sorted(missing)
        )
        assert not extra, f"{filename} has extra translation keys:\n" + "\n".join(
            f"  {key}" for key in sorted(extra)
        )
