"""Add a fixable Repairs flow and translated ConfigEntryError for missing MAC addresses."""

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


REPAIRS_CODE = '''"""Repairs flow for Weishaupt Modbus."""

from typing import Any

import probatio
from probatio.validators import MacAddress

from homeassistant.components.repairs import RepairsFlow
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.device_registry import format_mac
from homeassistant.helpers.selector import TextSelector

from .const import CONF, CONST


class MissingMacRepairFlow(RepairsFlow):
    """Prompt the user for a missing heat pump MAC address."""

    def __init__(self, entry_id: str) -> None:
        """Initialize the repair flow."""
        self._entry_id = entry_id

    async def async_step_init(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        """Collect and save the heat pump MAC address."""
        entry = self.hass.config_entries.async_get_entry(self._entry_id)
        if entry is None:
            return self.async_abort(reason="entry_not_found")

        errors: dict[str, str] = {}
        if user_input is not None:
            raw_mac = str(user_input.get(CONF.MAC, "")).strip()
            try:
                MacAddress()(raw_mac)
            except probatio.MacAddressInvalid:
                errors[CONF.MAC] = "invalid_mac"
            else:
                mac = format_mac(raw_mac)
                if any(
                    other.entry_id != entry.entry_id and other.unique_id == mac
                    for other in self.hass.config_entries.async_entries(CONST.DOMAIN)
                ):
                    errors[CONF.MAC] = "already_configured"
                else:
                    self.hass.config_entries.async_update_entry(
                        entry,
                        data={**entry.data, CONF.MAC: mac},
                        unique_id=mac,
                    )
                    self.hass.config_entries.async_schedule_reload(entry.entry_id)
                    return self.async_create_entry(title="", data={})

        return self.async_show_form(
            step_id="init",
            data_schema=probatio.Schema(
                {probatio.Required(CONF.MAC): TextSelector()}
            ),
            errors=errors,
            description_placeholders={"title": entry.title},
        )


async def async_create_fix_flow(
    hass: HomeAssistant,
    issue_id: str,
    data: dict[str, str | int | float | None] | None,
) -> RepairsFlow:
    """Create a fix flow for a missing MAC address."""
    entry_id = (
        data["entry_id"] if data and isinstance(data.get("entry_id"), str) else ""
    )
    return MissingMacRepairFlow(entry_id)
'''

TEST_REPAIRS_CODE = '''"""Tests for Weishaupt Modbus repair flows."""

from unittest.mock import MagicMock

import pytest

from custom_components.weishaupt_modbus.const import CONF, CONST
from custom_components.weishaupt_modbus.repairs import (
    MissingMacRepairFlow,
    async_create_fix_flow,
)
from homeassistant.data_entry_flow import FlowResultType


def _make_flow(
    entry: MagicMock | None,
    other_entries: list[MagicMock] | None = None,
) -> MissingMacRepairFlow:
    """Create a repair flow bound to a mocked Home Assistant instance."""
    flow = MissingMacRepairFlow("entry-1")
    hass = MagicMock()
    hass.config_entries.async_get_entry.return_value = entry
    hass.config_entries.async_entries.return_value = [
        *( [entry] if entry is not None else [] ),
        *(other_entries or []),
    ]
    flow.hass = hass
    return flow


@pytest.mark.asyncio
async def test_async_create_fix_flow() -> None:
    """Create a MissingMacRepairFlow with and without entry data."""
    flow = await async_create_fix_flow(
        MagicMock(),
        "missing_mac_entry-1",
        {"entry_id": "entry-1"},
    )
    assert isinstance(flow, MissingMacRepairFlow)
    assert flow._entry_id == "entry-1"

    empty_flow = await async_create_fix_flow(
        MagicMock(),
        "missing_mac_unknown",
        None,
    )
    assert isinstance(empty_flow, MissingMacRepairFlow)
    assert empty_flow._entry_id == ""


@pytest.mark.asyncio
async def test_repair_aborts_when_entry_missing() -> None:
    """Abort if the config entry was removed before opening the repair."""
    flow = _make_flow(None)
    result = await flow.async_step_init()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "entry_not_found"


@pytest.mark.asyncio
async def test_repair_shows_form() -> None:
    """Show the MAC address input form initially."""
    entry = MagicMock(entry_id="entry-1", title="Heat Pump", data={})
    flow = _make_flow(entry)

    result = await flow.async_step_init()

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"
    assert result["errors"] == {}


@pytest.mark.asyncio
async def test_repair_invalid_mac() -> None:
    """Reject an invalid MAC address inline."""
    entry = MagicMock(entry_id="entry-1", title="Heat Pump", data={})
    flow = _make_flow(entry)

    result = await flow.async_step_init({CONF.MAC: "not-a-mac"})

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF.MAC: "invalid_mac"}
    flow.hass.config_entries.async_update_entry.assert_not_called()


@pytest.mark.asyncio
async def test_repair_duplicate_mac() -> None:
    """Reject a MAC address already used by another config entry."""
    entry = MagicMock(entry_id="entry-1", title="Heat Pump", unique_id=None, data={})
    other = MagicMock(entry_id="entry-2", unique_id="aa:bb:cc:dd:ee:ff")
    flow = _make_flow(entry, [other])

    result = await flow.async_step_init({CONF.MAC: "AA:BB:CC:DD:EE:FF"})

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF.MAC: "already_configured"}
    flow.hass.config_entries.async_update_entry.assert_not_called()


@pytest.mark.asyncio
async def test_repair_saves_mac_and_reloads() -> None:
    """Normalize the MAC address, update the entry, and schedule a reload."""
    entry = MagicMock(
        entry_id="entry-1",
        title="Heat Pump",
        unique_id=None,
        data={CONF.HOST: "192.168.1.100", CONF.MAC: "CHANGEME"},
    )
    flow = _make_flow(entry)

    result = await flow.async_step_init({CONF.MAC: "AA:BB:CC:DD:EE:FF"})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    flow.hass.config_entries.async_update_entry.assert_called_once_with(
        entry,
        data={CONF.HOST: "192.168.1.100", CONF.MAC: "aa:bb:cc:dd:ee:ff"},
        unique_id="aa:bb:cc:dd:ee:ff",
    )
    flow.hass.config_entries.async_schedule_reload.assert_called_once_with("entry-1")
'''

TRANSLATIONS: dict[str, tuple[str, dict[str, object]]] = {
    "de.json": (
        "MAC-Adresse der Wärmepumpe fehlt. Bitte über die Reparatur oder Neukonfiguration eintragen.",
        {
            "title": "MAC-Adresse für {title} fehlt",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "MAC-Adresse eingeben",
                        "description": (
                            "Nach dem Upgrade auf V2 benötigt „{title}“ die "
                            "MAC-Adresse der Wärmepumpe, um sie eindeutig zu "
                            "identifizieren."
                        ),
                        "data": {"mac": "MAC-Adresse"},
                    }
                },
                "error": {
                    "invalid_mac": "Ungültige MAC-Adresse",
                    "already_configured": "Konto ist bereits konfiguriert",
                },
                "abort": {
                    "entry_not_found": "Konfigurationseintrag nicht gefunden",
                },
            },
        },
    ),
    "en.json": (
        "Heat pump MAC address is missing. Please set it via Repairs or Reconfigure.",
        {
            "title": "MAC address missing for {title}",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "Enter MAC address",
                        "description": (
                            'After upgrading to V2, "{title}" requires the '
                            "heat pump MAC address to uniquely identify it."
                        ),
                        "data": {"mac": "MAC address"},
                    }
                },
                "error": {
                    "invalid_mac": "Invalid MAC address",
                    "already_configured": "Account is already configured",
                },
                "abort": {
                    "entry_not_found": "Configuration entry not found",
                },
            },
        },
    ),
    "nl.json": (
        "MAC-adres van de warmtepomp ontbreekt. Stel dit in via Reparaties of Opnieuw configureren.",
        {
            "title": "MAC-adres ontbreekt voor {title}",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "MAC-adres invoeren",
                        "description": (
                            'Na de upgrade naar V2 heeft "{title}" het '
                            "MAC-adres van de warmtepomp nodig om deze uniek "
                            "te identificeren."
                        ),
                        "data": {"mac": "MAC-adres"},
                    }
                },
                "error": {
                    "invalid_mac": "Ongeldig MAC-adres",
                    "already_configured": "Account is reeds geconfigureerd",
                },
                "abort": {
                    "entry_not_found": "Configuratie-item niet gevonden",
                },
            },
        },
    ),
}


def main() -> None:
    """Run all patches relative to the repository root."""
    root = Path(__file__).resolve().parent
    base = root / "custom_components" / "weishaupt_modbus"

    # 1. Create repairs.py
    repairs_path = base / "repairs.py"
    repairs_path.write_text(REPAIRS_CODE, encoding="utf-8", newline="\n")
    print(f"Wrote {repairs_path}")

    # 2. Update __init__.py
    init_path = base / "__init__.py"
    replace_once(
        init_path,
        """from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .configentry import MyConfigEntry, MyData
from .const import CONF, CONST""",
        """from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers import issue_registry as ir

from .configentry import MyConfigEntry, MyData
from .const import CONF, CONST, MAC_PLACEHOLDER""",
    )
    replace_once(
        init_path,
        """PLATFORMS: list[str] = [
    "number",
    "select",
    "sensor",
    "switch",
]""",
        """PLATFORMS: list[str] = [
    "number",
    "select",
    "sensor",
    "switch",
]

MISSING_MAC_ISSUE_KEY = "missing_mac"


def _missing_mac_issue_id(entry_id: str) -> str:
    \"\"\"Return the repair issue ID for a config entry missing its MAC address.\"\"\"
    return f"{MISSING_MAC_ISSUE_KEY}_{entry_id}\"""",
    )
    replace_once(
        init_path,
        """    if entry.data.get(CONF.MAC) == "CHANGEME":
        _LOGGER.error("MAC Address not set. Reconfigure integration and set MAC")
        _LOGGER.error(
            "In case you need help: https://github.com/OStrama/weishaupt_modbus"
        )
        return False""",
        """    issue_id = _missing_mac_issue_id(entry.entry_id)
    if not entry.data.get(CONF.MAC) or entry.data.get(CONF.MAC) == MAC_PLACEHOLDER:
        ir.async_create_issue(
            hass,
            CONST.DOMAIN,
            issue_id,
            is_fixable=True,
            is_persistent=False,
            severity=ir.IssueSeverity.ERROR,
            translation_key=MISSING_MAC_ISSUE_KEY,
            translation_placeholders={"title": entry.title},
            data={"entry_id": entry.entry_id},
        )
        raise ConfigEntryError(
            translation_domain=CONST.DOMAIN,
            translation_key=MISSING_MAC_ISSUE_KEY,
        )

    ir.async_delete_issue(hass, CONST.DOMAIN, issue_id)""",
    )

    # 3. Update translations (de, en, nl)
    trans_dir = base / "translations"
    for filename, (exc_message, issue_block) in TRANSLATIONS.items():
        path = trans_dir / filename
        data = json.loads(path.read_text(encoding="utf-8"))
        data.setdefault("exceptions", {})["missing_mac"] = {"message": exc_message}
        data.setdefault("issues", {})["missing_mac"] = issue_block
        path.write_text(
            json.dumps(data, indent=4, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"Updated {path}")

    # 4. Update tests/test_init.py
    test_init_path = root / "tests" / "test_init.py"
    replace_once(
        test_init_path,
        "from custom_components.weishaupt_modbus.const import CONF\n",
        "from custom_components.weishaupt_modbus.const import CONF, CONST\n"
        "from homeassistant.exceptions import ConfigEntryError\n",
    )
    replace_once(
        test_init_path,
        """    with (
        patch(
            "custom_components.weishaupt_modbus.async_get_unit",
            return_value=MagicMock(),
        ) as mock_get_unit,""",
        """    with (
        patch(
            "custom_components.weishaupt_modbus.ir.async_delete_issue",
        ),
        patch(
            "custom_components.weishaupt_modbus.async_get_unit",
            return_value=MagicMock(),
        ) as mock_get_unit,""",
    )
    replace_once(
        test_init_path,
        """    with (
        patch(
            "custom_components.weishaupt_modbus.migrate_entities",
        ) as mock_migrate,""",
        """    with (
        patch(
            "custom_components.weishaupt_modbus.ir.async_delete_issue",
        ),
        patch(
            "custom_components.weishaupt_modbus.migrate_entities",
        ) as mock_migrate,""",
    )
    replace_once(
        test_init_path,
        """    with (
        patch(
            "custom_components.weishaupt_modbus.WebifConnection",
            return_value=webif_api,
        ) as mock_webif,""",
        """    with (
        patch(
            "custom_components.weishaupt_modbus.ir.async_delete_issue",
        ),
        patch(
            "custom_components.weishaupt_modbus.WebifConnection",
            return_value=webif_api,
        ) as mock_webif,""",
    )
    replace_once(
        test_init_path,
        """@pytest.mark.asyncio
async def test_async_setup_entry_with_placeholder_mac(caplog) -> None:
    \"\"\"Test that setup fails when the MAC address was not migrated/configured.\"\"\"
    hass = MagicMock()

    entry = MagicMock()
    entry.data = {
        CONF.MAC: "CHANGEME",
    }

    result = await async_setup_entry(hass, entry)

    assert result is False
    assert "MAC Address not set" in caplog.text""",
        """@pytest.mark.asyncio
async def test_async_setup_entry_with_placeholder_mac() -> None:
    \"\"\"Create a fixable repair issue and fail setup when MAC is a placeholder.\"\"\"
    hass = MagicMock()

    entry = MagicMock()
    entry.entry_id = "entry-1"
    entry.title = "Weishaupt Heat Pump"
    entry.data = {
        CONF.MAC: "CHANGEME",
    }

    with (
        patch(
            "custom_components.weishaupt_modbus.ir.async_create_issue",
        ) as mock_create_issue,
        pytest.raises(ConfigEntryError) as exc_info,
    ):
        await async_setup_entry(hass, entry)

    assert exc_info.value.translation_key == "missing_mac"
    mock_create_issue.assert_called_once()
    assert mock_create_issue.call_args.args[:3] == (
        hass,
        CONST.DOMAIN,
        "missing_mac_entry-1",
    )
    assert mock_create_issue.call_args.kwargs["is_fixable"] is True""",
    )

    # 5. Create tests/test_repairs.py
    test_repairs_path = root / "tests" / "test_repairs.py"
    test_repairs_path.write_text(TEST_REPAIRS_CODE, encoding="utf-8", newline="\n")
    print(f"Wrote {test_repairs_path}")

    print("Done.")


if __name__ == "__main__":
    main()
