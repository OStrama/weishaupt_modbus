#!/usr/bin/env python3
"""Apply Step 4: Home Assistant Polish & Cleanup."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CC_DIR = ROOT / "custom_components" / "weishaupt_modbus"
KENNFELD_DIR = CC_DIR / "kennfeld"
TESTS_DIR = ROOT / "tests"


def batch_async_add_entities() -> None:
    """1. Batch async_add_entities calls in number.py, select.py, and sensor.py."""
    # number.py
    number_path = CC_DIR / "number.py"
    number_path.write_text(
        '''"""Number."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .configentry import MyConfigEntry
from .modbus.descriptions.all import get_entities
from .modbus.descriptions.description import NumberDescription
from .modbus.entities import WeishauptNumber

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: MyConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the number platform."""
    weishaupt_coordinator = config_entry.runtime_data.weishaupt_coordinator

    entities = [
        WeishauptNumber(
            weishaupt_coordinator,
            description,
            config_entry,
        )
        for description in get_entities(config_entry)
        if isinstance(description, NumberDescription)
    ]

    async_add_entities(entities)
''',
        encoding="utf-8",
    )
    print(f"Updated {number_path.relative_to(ROOT)}")

    # select.py
    select_path = CC_DIR / "select.py"
    select_path.write_text(
        '''"""Select."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .configentry import MyConfigEntry
from .modbus.descriptions.all import get_entities
from .modbus.descriptions.description import SelectDescription
from .modbus.entities import WeishauptSelect

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: MyConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the select platform."""
    weishaupt_coordinator = config_entry.runtime_data.weishaupt_coordinator

    entities = [
        WeishauptSelect(
            weishaupt_coordinator,
            description,
            config_entry,
        )
        for description in get_entities(config_entry)
        if isinstance(description, SelectDescription)
    ]

    async_add_entities(entities)
''',
        encoding="utf-8",
    )
    print(f"Updated {select_path.relative_to(ROOT)}")

    # sensor.py
    sensor_path = CC_DIR / "sensor.py"
    sensor_path.write_text(
        '''"""Setting up sensor entities."""

import logging

from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .configentry import MyConfigEntry
from .modbus.descriptions.all import get_entities
from .modbus.descriptions.description import SensorDescription
from .modbus.entities import WeishauptSensor
from .webif.description.all import get_webif_entities
from .webif.description.description import WebifSensorDescription
from .webif.entity import WebifSensor

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: MyConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the sensor platform."""
    weishaupt_coordinator = config_entry.runtime_data.weishaupt_coordinator

    entities: list[WeishauptSensor | WebifSensor] = [
        WeishauptSensor(
            weishaupt_coordinator,
            description,
            config_entry,
        )
        for description in get_entities(config_entry)
        if isinstance(description, SensorDescription)
    ]

    webif_coordinator = config_entry.runtime_data.webif_coordinator
    if webif_coordinator is not None:  # pragma: no cover
        entities.extend(
            WebifSensor(
                webif_coordinator,
                description,
                config_entry,
            )
            for description in get_webif_entities(config_entry)
            if isinstance(description, WebifSensorDescription)
        )

    async_add_entities(entities)
''',
        encoding="utf-8",
    )
    print(f"Updated {sensor_path.relative_to(ROOT)}")


def remove_global_sensor_debug_loop() -> None:
    """2. Remove the global sensor unit debug loop in __init__.py and its test in test_init.py."""
    init_path = CC_DIR / "__init__.py"
    content = init_path.read_text(encoding="utf-8")

    debug_loop = """    for state in hass.states.async_all("sensor"):
        sensor_unit = state.attributes.get("unit_of_measurement")

        if not isinstance(sensor_unit, (str, type(None))):
            _LOGGER.error(
                "INVALID GLOBAL SENSOR UNIT: %s -> %r (%s), attributes=%r",
                state.entity_id,
                sensor_unit,
                type(sensor_unit).__name__,
                state.attributes,
            )
"""

    if debug_loop in content:
        content = content.replace(debug_loop, "", 1)
        init_path.write_text(content, encoding="utf-8")
        print(f"Updated {init_path.relative_to(ROOT)}")

    test_init_path = TESTS_DIR / "test_init.py"
    if test_init_path.exists():
        test_content = test_init_path.read_text(encoding="utf-8")
        marker = "\n\n@pytest.mark.asyncio\nasync def test_async_setup_entry_logs_invalid_sensor_unit"
        if marker in test_content:
            test_content = test_content.split(marker)[0] + "\n"
            test_init_path.write_text(test_content, encoding="utf-8")
            print(f"Updated {test_init_path.relative_to(ROOT)}")


def cleanup_kennfeld() -> None:
    """3. Disable runtime COMPILE_ALL_MISSING/CREATE_MISSING_PLOTS and rename weishaupt._wab8_kennfeld.*."""
    kennfeld_py = KENNFELD_DIR / "kennfeld.py"
    content = kennfeld_py.read_text(encoding="utf-8")

    content = content.replace(
        "COMPILE_ALL_MISSING: bool = True",
        "COMPILE_ALL_MISSING: bool = False",
    )
    content = content.replace(
        "CREATE_MISSING_PLOTS: bool = True",
        "CREATE_MISSING_PLOTS: bool = False",
    )
    kennfeld_py.write_text(content, encoding="utf-8")
    print(f"Updated {kennfeld_py.relative_to(ROOT)}")

    # Rename weishaupt._wab8_kennfeld.json and .svg -> weishaupt_wab8_kennfeld.*
    for ext in (".json", ".svg"):
        old_file = KENNFELD_DIR / f"weishaupt._wab8_kennfeld{ext}"
        new_file = KENNFELD_DIR / f"weishaupt_wab8_kennfeld{ext}"
        if old_file.exists():
            file_text = old_file.read_text(encoding="utf-8").replace(
                "weishaupt._wab8_kennfeld",
                "weishaupt_wab8_kennfeld",
            )
            new_file.write_text(file_text, encoding="utf-8")
            old_file.unlink()
            print(
                f"Renamed {old_file.relative_to(ROOT)} -> {new_file.relative_to(ROOT)}"
            )


def fix_test_import_and_manifest() -> None:
    """4. Fix import in tests/test_migrate_helpers.py and codeowners in manifest.json."""
    test_migrate_path = TESTS_DIR / "test_migrate_helpers.py"
    if test_migrate_path.exists():
        content = test_migrate_path.read_text(encoding="utf-8")
        old_import = (
            "from config.custom_components.weishaupt_modbus.const import CONF, CONST"
        )
        new_import = "from custom_components.weishaupt_modbus.const import CONF, CONST"
        if old_import in content:
            content = content.replace(old_import, new_import, 1)
            test_migrate_path.write_text(content, encoding="utf-8")
            print(f"Updated {test_migrate_path.relative_to(ROOT)}")

    manifest_path = CC_DIR / "manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["codeowners"] = ["@OStrama", "@MadOne"]
        manifest_path.write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"Updated {manifest_path.relative_to(ROOT)}")


def main() -> None:
    """Run all Step 4 polish and cleanup tasks."""
    batch_async_add_entities()
    remove_global_sensor_debug_loop()
    cleanup_kennfeld()
    fix_test_import_and_manifest()
    print("\nStep 4 (Home Assistant Polish & Cleanup) applied successfully!")


if __name__ == "__main__":
    main()
