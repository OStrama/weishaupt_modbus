"""Home Assistant integration initialization."""

import asyncio
import logging

from weishaupt_modbus_client import Weishaupt
from weishaupt_webif_api import WebifConnection

from homeassistant.components.modbus.connection import ModbusTcpParams, async_get_unit
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers import device_registry as dr, issue_registry as ir

from .configentry import MyConfigEntry, MyData
from .const import CONF, CONST, MAC_PLACEHOLDER
from .kennfeld.kennfeld import PowerMap
from .migrate_helpers import (
    active_subsystems,
    cleanup_disabled_entities,
    cleanup_heat_pump_layout_entities,
    migrate_entities,
)
from .modbus.coordinator import WeishauptCoordinator, scan_interval
from .profiles import pump_layout
from .webif.coordinator import WeishauptWebifCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[str] = [
    "number",
    "select",
    "sensor",
    "switch",
]

MISSING_MAC_ISSUE_KEY = "missing_mac"


def _missing_mac_issue_id(entry_id: str) -> str:
    """Return the repair issue ID for a config entry missing its MAC address."""
    return f"{MISSING_MAC_ISSUE_KEY}_{entry_id}"


async def async_setup_entry(hass: HomeAssistant, entry: MyConfigEntry) -> bool:
    """Set up entry."""

    # _LOGGER.warning(
    #    "Loading config_entry: %s",
    #    entry.entry_id,
    # )

    issue_id = _missing_mac_issue_id(entry.entry_id)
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

    ir.async_delete_issue(hass, CONST.DOMAIN, issue_id)

    if not entry.data.get(CONF.UID_MIGRATION, False):
        migrate_entities(entry, hass)

        hass.config_entries.async_update_entry(
            entry,
            data={
                **entry.data,
                CONF.UID_MIGRATION: True,
            },
        )

    mcu_lock = asyncio.Lock()

    webif_api: WebifConnection | None = None
    webif_coordinator: WeishauptWebifCoordinator | None = None

    try:
        if entry.data.get(CONF.CB_WEBIF):
            webif_api = WebifConnection(
                ip=entry.data[CONF.HOST],
                user=entry.data[CONF.USERNAME],
                password=entry.data[CONF.PASSWORD],
                normalized=True,
            )

            webif_coordinator = WeishauptWebifCoordinator(
                hass=hass,
                api=webif_api,
                entry=entry,
                mcu_lock=mcu_lock,
            )

            # An optional WebIF outage must not prevent Modbus setup.
            await webif_coordinator.async_refresh()

        readings = [
            "system",
            "heat_pump",
            "heating_circuit",
            "domestic_hot_water",
            "second_heat_source",
            "statistics",
            "io",
        ]
        if entry.data.get(CONF.HK2, False) is True:
            readings.append("heating_circuit2")
        if entry.data.get(CONF.HK3, False) is True:
            readings.append("heating_circuit3")
        if entry.data.get(CONF.HK4, False) is True:
            readings.append("heating_circuit4")
        if entry.data.get(CONF.HK5, False) is True:
            readings.append("heating_circuit5")

        params = ModbusTcpParams(
            host=entry.data[CONF.HOST],
            port=entry.data[CONF.PORT],
        )
        # New modbus-connection based device/coordinator.
        unit = async_get_unit(
            hass,
            entry,
            params,
            1,
        )
        layout = pump_layout(entry.data)
        cleanup_heat_pump_layout_entities(entry, hass, layout)
        cleanup_disabled_entities(entry, hass)
        device = Weishaupt(unit, readings, pump_layout=layout)
        weishaupt_coordinator = WeishauptCoordinator(
            hass=hass,
            device=device,
            mcu_lock=mcu_lock,
            update_interval=scan_interval(entry),
        )
        await weishaupt_coordinator.async_config_entry_first_refresh()

        entry.runtime_data = MyData(
            config_dir=hass.config.config_dir,
            hass=hass,
            powermap=None,
            weishaupt_coordinator=weishaupt_coordinator,
            webif_api=webif_api,
            webif_coordinator=webif_coordinator,
            mcu_lock=mcu_lock,
        )

        powermap = PowerMap(entry, hass)
        await powermap.initialize()
        entry.runtime_data.powermap = powermap

        # see https://community.home-assistant.io/t/config-flow-how-to-update-an-existing-entity/522442/8
        entry.async_on_unload(entry.add_update_listener(update_listener))

        # This is used to generate a strings.json file from hpconst.py

        # update_translation()

        # This creates each HA object for each platform your device requires.
        # It's done by calling the `async_setup_entry` function in each platform module.
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except Exception:
        if webif_api is not None:
            await webif_api.close()
        raise

    _LOGGER.info("Init done")

    return True


async def update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Update listener."""
    await hass.config_entries.async_reload(
        entry.entry_id
    )  # list of entry_ids created for file


async def async_migrate_entry(hass: HomeAssistant, config_entry: MyConfigEntry) -> bool:
    """Migrate old entry."""

    new_data = {**config_entry.data}
    _LOGGER.warning(
        "Starting config migration process. Current version: %s", config_entry.version
    )

    if config_entry.version < 2:
        _LOGGER.warning("Version <2 detected")
        new_data[CONF.PREFIX] = CONST.DEF_PREFIX
        new_data[CONF.DEVICE_POSTFIX] = ""
        new_data[CONF.KENNFELD_FILE] = CONST.DEF_KENNFELDFILE
    if config_entry.version < 3:
        _LOGGER.warning("Version <3 detected")
        new_data[CONF.HK2] = False
        new_data[CONF.HK3] = False
        new_data[CONF.HK4] = False
        new_data[CONF.HK5] = False
    if config_entry.version < 4:
        _LOGGER.warning("Version <4 detected")
        new_data[CONF.NAME_DEVICE_PREFIX] = False
        new_data[CONF.NAME_TOPIC_PREFIX] = False

    if config_entry.version < 5:
        _LOGGER.warning("Version <5 detected")
        new_data[CONF.CB_WEBIF] = False
        new_data[CONF.USERNAME] = ""
        new_data[CONF.PASSWORD] = ""
        new_data[CONF.WEBIF_TOKEN] = ""
        hass.config_entries.async_update_entry(
            config_entry, data=new_data, minor_version=1, version=5
        )
    if config_entry.version < 7:
        _LOGGER.warning("Version <7 detected")
        new_data[CONF.CB_WEBIF_MOCKUP_DATA] = False
    if config_entry.version < 8:
        _LOGGER.warning("Version <8 detected")
        new_data[CONF.CB_WEBIF_HK1] = False
        new_data[CONF.CB_WEBIF_HK2] = False
        new_data[CONF.CB_WEBIF_HK3] = False
        new_data[CONF.CB_WEBIF_HK4] = False
        new_data[CONF.CB_WEBIF_HK5] = False
        new_data[CONF.CB_WEBIF_WP] = False
        new_data[CONF.CB_WEBIF_2WEZ] = False
        new_data[CONF.CB_WEBIF_SATISTICS] = False
        hass.config_entries.async_update_entry(
            config_entry, data=new_data, minor_version=1, version=8
        )
        _LOGGER.warning("Config entries updated to version 8")

    if config_entry.version < 9:
        _LOGGER.warning("Version <9 detected")
        new_data[CONF.MAC] = "CHANGEME"
        hass.config_entries.async_update_entry(
            config_entry, data=new_data, minor_version=1, version=9
        )
        _LOGGER.warning("Config entries updated to version 9")
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload entry."""
    if entry.runtime_data.webif_api is not None:
        await entry.runtime_data.webif_api.close()

    return await hass.config_entries.async_unload_platforms(
        entry,
        PLATFORMS,
    )


async def async_remove_config_entry_device(
    hass: HomeAssistant,
    config_entry: MyConfigEntry,
    device_entry: dr.DeviceEntry,
) -> bool:
    """Allow removal of devices no longer enabled for this config entry."""
    mac = config_entry.data.get(CONF.MAC)
    if not mac or mac == MAC_PLACEHOLDER:
        return True
    active, _ = active_subsystems(config_entry)
    active_identifiers = {(CONST.DOMAIN, f"{mac}_{subsystem}") for subsystem in active}
    return not any(ident in active_identifiers for ident in device_entry.identifiers)
