"""Remove modbus_connection_device shim and pin HA 2026.12.2 / modbus-connection>=4.12.0."""

from pathlib import Path


def replace_once(path: Path, old: str, new: str) -> None:
    """Replace an exact snippet exactly once, failing loudly otherwise."""
    text = path.read_text(encoding="utf-8")
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"Expected 1 match in {path}, found {count}:\n{old}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8", newline="\n")
    print(f"Patched {path}")


def main() -> None:
    """Run all patches relative to the repository root."""
    root = Path(__file__).resolve().parent
    base = root / "custom_components" / "weishaupt_modbus"

    # 1. coordinator.py
    coordinator_path = base / "modbus" / "coordinator.py"
    replace_once(
        coordinator_path,
        "from typing import TYPE_CHECKING, override\n",
        "from typing import override\n",
    )
    replace_once(
        coordinator_path,
        "from modbus_connection.exceptions import ModbusError\n",
        "from modbus_connection.exceptions import ModbusError\n"
        "from modbus_connection.model import UpdateReport\n",
    )
    replace_once(
        coordinator_path,
        """if TYPE_CHECKING:
    from modbus_connection.model import UpdateReport
else:
    try:
        from modbus_connection.model import UpdateReport
    except ImportError:  # pragma: no cover
        from .weishaupt_modbus_client.model.modbus_connection_device import UpdateReport

        _LOGGER.debug("Using local Device/UpdateReport compatibility implementation")


""",
        "",
    )

    # 2. model/device.py
    device_path = base / "modbus" / "weishaupt_modbus_client" / "model" / "device.py"
    replace_once(
        device_path,
        "from typing import TYPE_CHECKING, Any\n",
        "from typing import Any\n",
    )
    replace_once(
        device_path,
        "from modbus_connection.model import Component, ResolvedField\n",
        "from modbus_connection.model import Component, Device, ResolvedField, UpdateReport\n",
    )
    replace_once(
        device_path,
        """if TYPE_CHECKING:
    from modbus_connection.model import Device, UpdateReport
else:
    try:
        from modbus_connection.model import Device, UpdateReport
    except ImportError:  # pragma: no cover
        from .modbus_connection_device import Device, UpdateReport

        _LOGGER.warning("Using local Device/UpdateReport compatibility implementation")

""",
        "",
    )

    # 3. tests/test_coordinator.py
    test_coord_path = root / "tests" / "test_coordinator.py"
    replace_once(
        test_coord_path,
        """from modbus_connection.exceptions import ModbusError
import pytest

from custom_components.weishaupt_modbus.modbus.coordinator import WeishauptCoordinator
from custom_components.weishaupt_modbus.modbus.weishaupt_modbus_client.model.modbus_connection_device import (
    UpdateReport,
)""",
        """from modbus_connection.exceptions import ModbusError
from modbus_connection.model import UpdateReport
import pytest

from custom_components.weishaupt_modbus.modbus.coordinator import WeishauptCoordinator""",
    )

    # 4. Delete compatibility shim
    shim_path = (
        base
        / "modbus"
        / "weishaupt_modbus_client"
        / "model"
        / "modbus_connection_device.py"
    )
    if shim_path.exists():
        shim_path.unlink()
        print(f"Deleted {shim_path}")
    else:
        print(f"Already absent: {shim_path}")

    # 5. Bump modbus-connection requirement in manifest.json
    manifest_path = base / "manifest.json"
    replace_once(
        manifest_path,
        '"modbus-connection>=4.10.1,<5"',
        '"modbus-connection>=4.12.0,<5"',
    )

    # 6. Pin minimum HA version in hacs.json
    hacs_path = root / "hacs.json"
    hacs_path.write_text(
        '{\n  "name": "Weishaupt Modbus",\n  "homeassistant": "2026.12.2"\n}\n',
        encoding="utf-8",
        newline="\n",
    )
    print(f"Updated {hacs_path}")

    print("Done.")


if __name__ == "__main__":
    main()
