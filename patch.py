"""Add an options flow for the Modbus poll interval (V2 / probatio)."""

import json
from pathlib import Path


def replace_once(path: Path, old: str, new: str) -> None:
    """Replace an exact snippet exactly once, failing loudly otherwise."""
    text = path.read_text(encoding="utf-8")
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"Expected 1 match in {path}, found {count}:\n{old}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8", newline="\n")
    print(f"Patched {path}")


OPTION_LABELS = {
    "de.json": "Abfrageintervall (Sekunden)",
    "en.json": "Poll interval (seconds)",
    "nl.json": "Pollinterval (seconden)",
}


def main() -> None:
    """Run all patches relative to the repository root."""
    root = Path(__file__).resolve().parent
    base = root / "custom_components" / "weishaupt_modbus"

    # 1. const.py
    const_path = base / "const.py"
    replace_once(
        const_path,
        """    DOMAIN: str = "weishaupt_modbus"
    SCAN_INTERVAL: timedelta = timedelta(seconds=30)
    UNIQUE_ID: str = "unique_id\"""",
        """    DOMAIN: str = "weishaupt_modbus"
    SCAN_INTERVAL: timedelta = timedelta(seconds=10)
    # Options-flow key and bounds for the Modbus poll interval.
    # Below 5 seconds polls can overlap on controllers with many circuits.
    OPTION_SCAN_INTERVAL: str = "scan_interval"
    SCAN_INTERVAL_MIN_SECONDS: int = 5
    SCAN_INTERVAL_MAX_SECONDS: int = 600
    UNIQUE_ID: str = "unique_id\"""",
    )

    # 2. modbus/coordinator.py
    coord_path = base / "modbus" / "coordinator.py"
    replace_once(
        coord_path,
        """from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .weishaupt_modbus_client.model.device import Weishaupt""",
        """from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from ..const import CONST
from .weishaupt_modbus_client.model.device import Weishaupt""",
    )
    replace_once(
        coord_path,
        """class WeishauptCoordinator(DataUpdateCoordinator[UpdateReport]):
    \"\"\"Coordinate updates for a Weishaupt device.\"\"\"

    _failed: frozenset[str] = frozenset()

    def __init__(
        self,
        hass: HomeAssistant,
        device: Weishaupt,
        mcu_lock: asyncio.Lock,
    ) -> None:
        \"\"\"Initialize the Weishaupt coordinator.\"\"\"
        super().__init__(
            hass,
            _LOGGER,
            name="Weishaupt",
            update_interval=timedelta(seconds=10),
        )""",
        """def scan_interval(config_entry: ConfigEntry) -> timedelta:
    \"\"\"Return the poll interval from entry options, or the default.\"\"\"
    seconds = config_entry.options.get(
        CONST.OPTION_SCAN_INTERVAL,
        int(CONST.SCAN_INTERVAL.total_seconds()),
    )
    return timedelta(seconds=int(seconds))


class WeishauptCoordinator(DataUpdateCoordinator[UpdateReport]):
    \"\"\"Coordinate updates for a Weishaupt device.\"\"\"

    _failed: frozenset[str] = frozenset()

    def __init__(
        self,
        hass: HomeAssistant,
        device: Weishaupt,
        mcu_lock: asyncio.Lock,
        update_interval: timedelta = CONST.SCAN_INTERVAL,
    ) -> None:
        \"\"\"Initialize the Weishaupt coordinator.\"\"\"
        super().__init__(
            hass,
            _LOGGER,
            name="Weishaupt",
            update_interval=update_interval,
        )""",
    )

    # 3. __init__.py
    init_path = base / "__init__.py"
    replace_once(
        init_path,
        "from .modbus.coordinator import WeishauptCoordinator\n",
        "from .modbus.coordinator import WeishauptCoordinator, scan_interval\n",
    )
    replace_once(
        init_path,
        """    weishaupt_coordinator = WeishauptCoordinator(
        hass=hass,
        # entry=entry,
        device=device,
        # interval=timedelta(seconds=30),
        mcu_lock=mcu_lock,
    )""",
        """    weishaupt_coordinator = WeishauptCoordinator(
        hass=hass,
        device=device,
        mcu_lock=mcu_lock,
        update_interval=scan_interval(entry),
    )""",
    )

    # 4. config_flow.py
    cf_path = base / "config_flow.py"
    replace_once(
        cf_path,
        "from homeassistant.core import HomeAssistant\n",
        "from homeassistant.core import HomeAssistant, callback\n",
    )
    replace_once(
        cf_path,
        """    VERSION = 9
    MINOR_VERSION = 1

    def __init__(self) -> None:""",
        """    VERSION = 9
    MINOR_VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        \"\"\"Return the options flow for this entry.\"\"\"
        return OptionsFlow()

    def __init__(self) -> None:""",
    )
    replace_once(
        cf_path,
        "async def check_modbus_connection(host: str, port: int) -> bool:",
        """class OptionsFlow(config_entries.OptionsFlow):
    \"\"\"Runtime settings stored in entry.options.\"\"\"

    async def async_step_init(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        \"\"\"Show and save the poll interval option.\"\"\"
        if user_input is not None:
            interval = int(user_input[CONST.OPTION_SCAN_INTERVAL])
            return self.async_create_entry(
                data={CONST.OPTION_SCAN_INTERVAL: interval}
            )

        current = self.config_entry.options.get(
            CONST.OPTION_SCAN_INTERVAL,
            int(CONST.SCAN_INTERVAL.total_seconds()),
        )
        schema = probatio.Schema(
            {
                probatio.Required(
                    schema=CONST.OPTION_SCAN_INTERVAL,
                    default=current,
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=CONST.SCAN_INTERVAL_MIN_SECONDS,
                        max=CONST.SCAN_INTERVAL_MAX_SECONDS,
                        step=1,
                        mode=NumberSelectorMode.BOX,
                    )
                )
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)


async def check_modbus_connection(host: str, port: int) -> bool:""",
    )

    # 5. translations/{de,en,nl}.json
    trans_dir = base / "translations"
    for filename, label in OPTION_LABELS.items():
        path = trans_dir / filename
        data = json.loads(path.read_text(encoding="utf-8"))
        data["options"] = {
            "step": {
                "init": {
                    "data": {
                        "scan_interval": label,
                    }
                }
            }
        }
        path.write_text(
            json.dumps(data, indent=4, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"Updated {path}")

    # 6. tests/test_coordinator.py
    test_coord_path = root / "tests" / "test_coordinator.py"
    replace_once(
        test_coord_path,
        """import asyncio
from unittest.mock import AsyncMock, MagicMock

from modbus_connection.exceptions import ModbusError
from modbus_connection.model import UpdateReport
import pytest

from custom_components.weishaupt_modbus.modbus.coordinator import WeishauptCoordinator""",
        """import asyncio
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from modbus_connection.exceptions import ModbusError
from modbus_connection.model import UpdateReport
import pytest

from custom_components.weishaupt_modbus.const import CONST
from custom_components.weishaupt_modbus.modbus.coordinator import (
    WeishauptCoordinator,
    scan_interval,
)""",
    )
    coord_text = test_coord_path.read_text(encoding="utf-8")
    coord_text += """

def test_scan_interval_defaults_and_options() -> None:
    \"\"\"Return the configured option interval or the default.\"\"\"
    assert scan_interval(SimpleNamespace(options={})) == CONST.SCAN_INTERVAL
    assert scan_interval(
        SimpleNamespace(options={CONST.OPTION_SCAN_INTERVAL: 45})
    ) == timedelta(seconds=45)
"""
    test_coord_path.write_text(coord_text, encoding="utf-8", newline="\n")
    print(f"Patched {test_coord_path}")

    # 7. tests/test_config_flow.py
    test_cf_path = root / "tests" / "test_config_flow.py"
    cf_text = test_cf_path.read_text(encoding="utf-8")
    cf_text += """

async def test_options_flow_sets_poll_interval(
    hass: HomeAssistant,
    enable_custom_integrations: None,
) -> None:
    \"\"\"Test setting the Modbus poll interval via the options flow.\"\"\"
    with (
        patch(
            "custom_components.weishaupt_modbus.config_flow.check_modbus_connection",
            new=AsyncMock(),
        ),
        patch(
            "custom_components.weishaupt_modbus.async_setup_entry",
            new=AsyncMock(return_value=True),
        ),
    ):
        result = await hass.config_entries.flow.async_init(
            CONST.DOMAIN,
            context={"source": SOURCE_USER},
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF.HOST: "10.10.1.225",
                CONF.MAC: "AA:BB:CC:DD:EE:FF",
                CONF.PORT: 502,
            },
        )

    entry = hass.config_entries.async_entries(CONST.DOMAIN)[0]

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"

    with patch(
        "custom_components.weishaupt_modbus.async_setup_entry",
        new=AsyncMock(return_value=True),
    ):
        result = await hass.config_entries.options.async_configure(
            result["flow_id"],
            {CONST.OPTION_SCAN_INTERVAL: 60},
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {CONST.OPTION_SCAN_INTERVAL: 60}


async def test_options_flow_rejects_out_of_range_poll_interval(
    hass: HomeAssistant,
    enable_custom_integrations: None,
) -> None:
    \"\"\"Test that an out-of-range poll interval is rejected.\"\"\"
    with (
        patch(
            "custom_components.weishaupt_modbus.config_flow.check_modbus_connection",
            new=AsyncMock(),
        ),
        patch(
            "custom_components.weishaupt_modbus.async_setup_entry",
            new=AsyncMock(return_value=True),
        ),
    ):
        result = await hass.config_entries.flow.async_init(
            CONST.DOMAIN,
            context={"source": SOURCE_USER},
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF.HOST: "10.10.1.225",
                CONF.MAC: "AA:BB:CC:DD:EE:FF",
                CONF.PORT: 502,
            },
        )

    entry = hass.config_entries.async_entries(CONST.DOMAIN)[0]

    result = await hass.config_entries.options.async_init(entry.entry_id)
    with pytest.raises(InvalidData):
        await hass.config_entries.options.async_configure(
            result["flow_id"],
            {CONST.OPTION_SCAN_INTERVAL: 1},
        )
"""
    test_cf_path.write_text(cf_text, encoding="utf-8", newline="\n")
    print(f"Patched {test_cf_path}")

    print("Done.")


if __name__ == "__main__":
    main()
