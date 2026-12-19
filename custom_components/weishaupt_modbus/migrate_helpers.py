"""Helpers for entity migration."""

from dataclasses import dataclass
import logging

from custom_components.weishaupt_modbus.configentry import MyConfigEntry
from custom_components.weishaupt_modbus.const import (
    CONF,
    CONST,
    MAC_PLACEHOLDER,
    DeviceConstants,
)
from custom_components.weishaupt_modbus.modbus.descriptions.description import (
    EntityDescription,
    NumberDescription,
    SelectDescription,
)
from custom_components.weishaupt_modbus.modbus.descriptions.heat_pump import (
    heat_pump_entities,
)
from custom_components.weishaupt_modbus.modbus.weishaupt_modbus_client.model.heat_pump import (
    PumpLayout,
)

# from homeassistant.components.device_tracker import config_entry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

# from .configentry import MyConfigEntry
# from .const import CONF, CONST, DeviceConstants

_LOGGER = logging.getLogger(__name__)


def old_unique_id(postfix: str | None, prefix: str | None, old_name: str) -> str:
    """Create an UID according to old style."""

    if postfix:
        postfix = f"_{postfix}"
    else:
        postfix = ""

    if prefix is None:
        prefix = ""

    return f"{prefix}{old_name}{postfix}"


def new_unique_id(base_id: str, mac: str) -> str:
    """Create an UID according to new style."""
    return f"{mac}_{base_id}"


def old_device_identifier(
    device: str,
    postfix: str | None,
) -> str:
    """Create an old device identifier."""
    if postfix is None:
        postfix = ""
    if postfix != "":
        postfix = "_" + postfix
    return device + postfix


def migrate_entities(config_entry: MyConfigEntry, hass: HomeAssistant) -> None:
    """Migrate entities from old unique_id to new unique_id."""

    # _LOGGER.warning("Starting entity migration!")

    postfix = config_entry.data.get(CONF.DEVICE_POSTFIX)
    prefix = config_entry.data.get(CONF.PREFIX)

    mac = config_entry.data.get(CONF.MAC)
    if not mac or mac == "CHANGEME":
        return

    entity_registry = er.async_get(hass)
    unique_id_migrations: dict[str, str] = {}
    for migration in MIGRATION:
        old_uid = old_unique_id(postfix, prefix, migration.name)
        new_uid = new_unique_id(migration.new_key, mac)
        unique_id_migrations.setdefault(old_uid, new_uid)
    # _LOGGER.warning("Migration map: %s", unique_id_migrations)

    deletions = DELETIONS + remove_heating_circuit_entities(config_entry, hass)

    unique_id_deletions: set[str] = set()
    for deletion in deletions:
        old_uid = old_unique_id(postfix, prefix, deletion)
        unique_id_deletions.add(old_uid)
    # _LOGGER.debug("Deletion list: %s", unique_id_deletions)

    entities = entity_registry.entities.get_entries_for_config_entry_id(
        config_entry.entry_id
    )
    # _LOGGER.warning(
    #    "Entity migration: config_entry_id=%s, entity_count=%d",
    #    config_entry.entry_id,
    #    len(entities),
    # )

    for entity in entities:
        # Delte ids that were converted from Sensor to Select or Switch
        if entity.unique_id in unique_id_deletions:
            _LOGGER.info(
                "Removing obsolete entity: %s (%s)",
                entity.entity_id,
                entity.unique_id,
            )
            entity_registry.async_remove(entity.entity_id)
            continue

        # Rename entities that
        old_entity_uid = entity.unique_id
        new_entity_uid = unique_id_migrations.get(old_entity_uid)
        _LOGGER.warning(
            "Old id: %s; new id: %s",
            old_entity_uid,
            new_entity_uid,
        )
        if new_entity_uid is None:
            continue

        entity_registry.async_update_entity(
            entity.entity_id,
            new_unique_id=new_entity_uid,
        )

        _LOGGER.warning(
            "Changed old UID: %s to new UID: %s",
            old_entity_uid,
            new_entity_uid,
        )
    dev_registry = dr.async_get(hass)

    for dev_migration in DEVICE_MIGRATIONS:
        old_device = old_device_identifier(
            dev_migration.old_device,
            postfix,
        )

        old_identifiers = (CONST.DOMAIN, old_device)

        # device = dev_registry.async_get_device(
        #    identifiers=old_identifiers,
        # )
        device = dev_registry.async_get_device_by_identifier(
            old_identifiers,
            config_entry.entry_id,
        )

        if device is None:
            _LOGGER.debug(
                "No legacy device found for identifiers: %s",
                old_identifiers,
            )
            continue

        if (
            (
                dev_migration.report_name == "heating_circuit2"
                and config_entry.data.get(CONF.HK2) is False
            )
            or (
                dev_migration.report_name == "heating_circuit3"
                and config_entry.data.get(CONF.HK3) is False
            )
            or (
                dev_migration.report_name == "heating_circuit4"
                and config_entry.data.get(CONF.HK4) is False
            )
            or (
                dev_migration.report_name == "heating_circuit5"
                and config_entry.data.get(CONF.HK5) is False
            )
        ):
            _LOGGER.info(
                "Removing inactive heating circuit device: %s",
                old_identifiers,
            )
            dev_registry.async_remove_device(device.id)
            continue

        new_identifiers = {
            (
                CONST.DOMAIN,
                f"{mac}_{dev_migration.report_name}",
            )
        }
        _LOGGER.info(
            "Migrating device: %s -> %s",
            old_identifiers,
            new_identifiers,
        )

        dev_registry.async_update_device(
            device.id,
            new_identifiers=new_identifiers,
        )


@dataclass(frozen=True)
class OldModbusItem:
    """Legacy Modbus item for entity migration."""

    name: str
    new_key: str


OLD_MODBUS_SYS_ITEMS: tuple[OldModbusItem, ...] = (
    OldModbusItem(
        name="Aussentemperatur",
        new_key="system_outside_temperature",
    ),
    OldModbusItem(
        name="Luftansaugtemperatur",
        new_key="system_intake_temperature",
    ),
    OldModbusItem(
        name="Fehler",
        new_key="system_error",
    ),
    OldModbusItem(
        name="Warnung",
        new_key="system_warning",
    ),
    OldModbusItem(
        name="Fehlerfrei",
        new_key="system_error_free",
    ),
    OldModbusItem(
        name="Betriebsanzeige",
        new_key="system_operating_display",
    ),
    OldModbusItem(
        name="Systembetriebsart",
        new_key="system_operating_mode",
    ),
    OldModbusItem(
        name="SollwertPV",
        new_key="system_pv_setpoint",
    ),
)


HEAT_PUMP_UID_MIGRATIONS: tuple[OldModbusItem, ...] = (
    OldModbusItem(
        name="Betrieb",
        new_key="heat_pump_operation",
    ),
    OldModbusItem(
        name="Störmeldung",
        new_key="heat_pump_fault",
    ),
    OldModbusItem(
        name="Leistungsanforderung",
        new_key="heat_pump_power_request",
    ),
    OldModbusItem(
        name="Vorlauftemperatur",
        new_key="heat_pump_flow_temperature",
    ),
    OldModbusItem(
        name="Rücklauftemperatur",
        new_key="heat_pump_return_temperature",
    ),
    OldModbusItem(
        name="Verdampfungstemperatur",
        new_key="heat_pump_evaporation_temperature",
    ),
    OldModbusItem(
        name="Verdichtersauggastemp",
        new_key="heat_pump_compressor_suction_temperature",
    ),
    OldModbusItem(
        name="Weichentemperatur",
        new_key="heat_pump_diverter_temperature",
    ),
    OldModbusItem(
        name="Anforderung(Vorlauf regenerativ)",
        new_key="heat_pump_regenerative_flow_temperature",
    ),
    OldModbusItem(
        name="Puffertemperatur?",
        new_key="heat_pump_buffer_temperature",
    ),
    OldModbusItem(
        name="Vorlauftemperatur präzise(Summenvorlauf(B7))",
        new_key="heat_pump_precise_flow_temperature",
    ),
    OldModbusItem(
        name="Konfiguration",
        new_key="heat_pump_configuration",
    ),
    OldModbusItem(
        name="Ruhemodus",
        new_key="heat_pump_rest_mode",
    ),
    OldModbusItem(
        name="Pumpe Einschaltart",
        new_key="heat_pump_pump_start_type",
    ),
    OldModbusItem(
        name="Sollwert Pumpe Leistung Heizen",
        new_key="heat_pump_heating_pump_power_setpoint",
    ),
    OldModbusItem(
        name="Sollwert Pumpe Leistung Kühlen",
        new_key="heat_pump_cooling_pump_power_setpoint",
    ),
    OldModbusItem(
        name="Sollwert Pumpe Leistung Warmwasser",
        new_key="heat_pump_hot_water_pump_power_setpoint",
    ),
    OldModbusItem(
        name="Sollwert Pumpe Leistung Abtaubetrieb",
        new_key="heat_pump_defrost_pump_power_setpoint",
    ),
    OldModbusItem(
        name="Sollwert Volumenstrom Heizen",
        new_key="heat_pump_heating_flow_rate_setpoint",
    ),
    OldModbusItem(
        name="Sollwert Volumenstrom Kühlen",
        new_key="heat_pump_cooling_flow_rate_setpoint",
    ),
    OldModbusItem(
        name="Sollwert Volumenstrom Warmwasser",
        new_key="heat_pump_hot_water_flow_rate_setpoint",
    ),
)

HZ_UID_MAPPINGS: tuple[tuple[str, str], ...] = (
    ("Raumsolltemperatur", "room_target_temperature"),
    ("Raumtemperatur", "room_temperature"),
    ("Raumfeuchte", "room_humidity"),
    ("Vorlaufsolltemperatur", "flow_target_temperature"),
    ("HZ_Vorlauftemperatur", "flow_temperature"),
    ("Adr. 31106", "adr31106"),
    ("HZ_Konfiguration", "water_configuration"),
    ("Anforderung Typ", "demand"),
    ("Betriebsart", "operation_mode"),
    ("Pause / Party", "party_pause"),
    ("Raumsolltemperatur Komfort", "comfort_room_target_temperature"),
    ("Raumsolltemperatur Normal", "normal_room_target_temperature"),
    ("Raumsolltemperatur Absenk", "lowering_room_target_temperature"),
    ("Heizkennlinie", "heating_curve"),
    ("Sommer Winter Umschaltung", "summer_winter_switch_temperature"),
    ("Heizen Konstanttemperatur", "constant_heating_temperature"),
    ("Heizen Konstanttemp Absenk", "constant_heating_lowering_temperature"),
    ("Kühlen Konstanttemperatur", "constant_cooling_temperature"),
)

HEATING_CIRCUIT_UID_MIGRATIONS: tuple[OldModbusItem, ...] = tuple(
    OldModbusItem(
        name=f"{old_name}{suffix}",
        new_key=f"{report_name}_{new_key}",
    )
    for circuit, (report_name, suffix) in enumerate(
        (
            ("heating_circuit", ""),
            ("heating_circuit2", "2"),
            ("heating_circuit3", "3"),
            ("heating_circuit4", "4"),
            ("heating_circuit5", "5"),
        )
    )
    for old_name, new_key in HZ_UID_MAPPINGS
)

DOMESTIC_HOT_WATER_UID_MIGRATIONS: tuple[OldModbusItem, ...] = (
    OldModbusItem(
        name="Warmwassersolltemperatur",
        new_key="domestic_hot_water_target_temperature",
    ),
    OldModbusItem(
        name="Warmwassertemperatur",
        new_key="domestic_hot_water_temperature",
    ),
    OldModbusItem(
        name="WW_Konfiguration",
        new_key="domestic_hot_water_configuration",
    ),
    OldModbusItem(
        name="Warmwasser Push",
        new_key="domestic_hot_water_push",
    ),
    OldModbusItem(
        name="Warmwasser Normal",
        new_key="domestic_hot_water_normal_temperature",
    ),
    OldModbusItem(
        name="Warmwasser Absenk",
        new_key="domestic_hot_water_lowering_temperature",
    ),
    OldModbusItem(
        name="SG Ready Anhebung",
        new_key="domestic_hot_water_sg_ready_raise",
    ),
)

SECOND_HEAT_SOURCE_UID_MIGRATIONS: tuple[OldModbusItem, ...] = (
    OldModbusItem(
        name="Status 2. WEZ",
        new_key="second_heat_source_status",
    ),
    OldModbusItem(
        name="Schaltspiele E-Heizung 1",
        new_key="second_heat_source_electric_heater_1_switch_cycles",
    ),
    OldModbusItem(
        name="Betriebsstunden E1",
        new_key="second_heat_source_electric_heater_1_operating_hours",
    ),
    OldModbusItem(
        name="Status E-Heizung 1",
        new_key="second_heat_source_electric_heater_1_status",
    ),
    OldModbusItem(
        name="Status E-Heizung 2",
        new_key="second_heat_source_electric_heater_2_status",
    ),
    OldModbusItem(
        name="Schaltspiele E-Heizung 2",
        new_key="second_heat_source_electric_heater_2_switch_cycles",
    ),
    OldModbusItem(
        name="Betriebsstunden E2",
        new_key="second_heat_source_electric_heater_2_operating_hours",
    ),
    OldModbusItem(
        name="W2_Konfiguration",
        new_key="second_heat_source_configuration",
    ),
    OldModbusItem(
        name="Konfiguration EP1",
        new_key="second_heat_source_electric_heater_1_configuration",
    ),
    OldModbusItem(
        name="Konfiguration EP2",
        new_key="second_heat_source_electric_heater_2_configuration",
    ),
    OldModbusItem(
        name="Grenztemperatur",
        new_key="second_heat_source_limit_temperature",
    ),
    OldModbusItem(
        name="Bivalenztemperatur",
        new_key="second_heat_source_bivalence_temperature",
    ),
    OldModbusItem(
        name="Bivalenztemperatur WW",
        new_key="second_heat_source_bivalence_temperature_hot_water",
    ),
)

STATISTICS_UID_MIGRATIONS: tuple[OldModbusItem, ...] = (
    OldModbusItem(
        name="Gesamt Energie heute",
        new_key="statistics_total_energy_today",
    ),
    OldModbusItem(
        name="Gesamt Energie gestern",
        new_key="statistics_total_energy_yesterday",
    ),
    OldModbusItem(
        name="Gesamt Energie Monat",
        new_key="statistics_total_energy_month",
    ),
    OldModbusItem(
        name="Gesamt Energie Jahr",
        new_key="statistics_total_energy_year",
    ),
    OldModbusItem(
        name="Heizen Energie heute",
        new_key="statistics_heating_energy_today",
    ),
    OldModbusItem(
        name="Heizen Energie gestern",
        new_key="statistics_heating_energy_yesterday",
    ),
    OldModbusItem(
        name="Heizen Energie Monat",
        new_key="statistics_heating_energy_month",
    ),
    OldModbusItem(
        name="Heizen Energie Jahr",
        new_key="statistics_heating_energy_year",
    ),
    OldModbusItem(
        name="Warmwasser Energie heute",
        new_key="statistics_hot_water_energy_today",
    ),
    OldModbusItem(
        name="Warmwasser Energie gestern",
        new_key="statistics_hot_water_energy_yesterday",
    ),
    OldModbusItem(
        name="Warmwasser Energie Monat",
        new_key="statistics_hot_water_energy_month",
    ),
    OldModbusItem(
        name="Warmwasser Energie Jahr",
        new_key="statistics_hot_water_energy_year",
    ),
    OldModbusItem(
        name="Kühlen Energie heute",
        new_key="statistics_cooling_energy_today",
    ),
    OldModbusItem(
        name="Kühlen Energie gestern",
        new_key="statistics_cooling_energy_yesterday",
    ),
    OldModbusItem(
        name="Kühlen Energie Monat",
        new_key="statistics_cooling_energy_month",
    ),
    OldModbusItem(
        name="Kühlen Energie Jahr",
        new_key="statistics_cooling_energy_year",
    ),
    OldModbusItem(
        name="Abtauen Energie heute",
        new_key="statistics_defrost_energy_today",
    ),
    OldModbusItem(
        name="Abtauen Energie gestern",
        new_key="statistics_defrost_energy_yesterday",
    ),
    OldModbusItem(
        name="Abtauen Energie Monat",
        new_key="statistics_defrost_energy_month",
    ),
    OldModbusItem(
        name="Abtauen Energie Jahr",
        new_key="statistics_defrost_energy_year",
    ),
    OldModbusItem(
        name="Gesamt Energie II heute",
        new_key="statistics_total_energy_2_today",
    ),
    OldModbusItem(
        name="Gesamt Energie II gestern",
        new_key="statistics_total_energy_2_yesterday",
    ),
    OldModbusItem(
        name="Gesamt Energie II Monat",
        new_key="statistics_total_energy_2_month",
    ),
    OldModbusItem(
        name="Gesamt Energie II Jahr",
        new_key="statistics_total_energy_2_year",
    ),
    OldModbusItem(
        name="Elektr. Energie heute",
        new_key="statistics_electric_energy_today",
    ),
    OldModbusItem(
        name="Elektr. Energie gestern",
        new_key="statistics_electric_energy_yesterday",
    ),
    OldModbusItem(
        name="Elektr. Energie Monat",
        new_key="statistics_electric_energy_month",
    ),
    OldModbusItem(
        name="Elektr. Energie Jahr",
        new_key="statistics_electric_energy_year",
    ),
    OldModbusItem(
        name="Adr. 36801",
        new_key="statistics_adr36801",
    ),
)


IO_UID_MIGRATIONS: tuple[OldModbusItem, ...] = (
    OldModbusItem(
        name="SG-Ready 1",
        new_key="io_sensor_sg_ready_1",
    ),
    OldModbusItem(
        name="SG-Ready 2",
        new_key="io_sensor_sg_ready_2",
    ),
    OldModbusItem(
        name="Ausgang H1.2",
        new_key="io_sensor_input_output_h1_2",
    ),
    OldModbusItem(
        name="Ausgang H1.3",
        new_key="io_sensor_output_h1_3",
    ),
    OldModbusItem(
        name="Ausgang H1.4",
        new_key="io_sensor_output_h1_4",
    ),
    OldModbusItem(
        name="Ausgang H1.5",
        new_key="io_sensor_output_h1_5",
    ),
    OldModbusItem(
        name="Eingang DE1",
        new_key="io_sensor_input_de1",
    ),
    OldModbusItem(
        name="Eingang DE2",
        new_key="io_sensor_input_de2",
    ),
    OldModbusItem(
        name="Konf. Eingang SGR1",
        new_key="io_select_sg_ready_1",
    ),
    OldModbusItem(
        name="Konf. Eingang SGR2",
        new_key="io_select_sg_ready_2",
    ),
    OldModbusItem(
        name="Konf. Ausgang H1.2",
        new_key="io_select_output_h1_2",
    ),
    OldModbusItem(
        name="Konf. Ausgang  H1.3",
        new_key="io_select_output_h1_3",
    ),
    OldModbusItem(
        name="Konf. Ausgang  H1.4",
        new_key="io_select_output_h1_4",
    ),
    OldModbusItem(
        name="Konf. Ausgang  H1.5",
        new_key="io_select_output_h1_5",
    ),
    OldModbusItem(
        name="Konf. Eingang DE1",
        new_key="io_select_input_de1",
    ),
    OldModbusItem(
        name="Konf. Eingang DE2",
        new_key="io_select_input_de2",
    ),
)

CALCULATED_UID_MIGRATIONS = (
    # old calculated COP sensors
    OldModbusItem(
        name="Tagesarbeitszahl heute",
        new_key="statistics_daily_cop",
    ),
    OldModbusItem(
        name="Tagesarbeitszahl gestern",
        new_key="statistics_yesterday_cop",
    ),
    OldModbusItem(
        name="Monatsarbeitszahl",
        new_key="statistics_monthly_cop",
    ),
    OldModbusItem(
        name="Jahresarbeitszahl",
        new_key="statistics_yearly_cop",
    ),
    # need exact old names
    OldModbusItem(
        name="Wärmeleistung",
        new_key="heat_pump_thermal_power",
    ),
    OldModbusItem(
        name="Spreizung",
        new_key="heat_pump_temperature_spread",
    ),
)

WEBIF_HZ_UID_MAPPINGS: tuple[tuple[str, str], ...] = (
    ("Außentemperatur", "outside_temperature"),
    ("AT Mittelwert", "outside_temperature_average"),
    ("AT Langzeitwert", "outside_temperature_long_term"),
    ("Raumsolltemperatur", "room_target_temperature"),
    ("Vorlaufsolltemperatur", "flow_target_temperature"),
    ("Vorlauftemperatur", "flow_temperature"),
)

WEBIF_HEATING_CIRCUIT_UID_MIGRATIONS: tuple[OldModbusItem, ...] = tuple(
    OldModbusItem(
        name=f"{old_name}{suffix}",
        new_key=f"webif_{report_name}_{new_key}",
    )
    for report_name, suffix in (
        ("heating_circuit", ""),
        ("heating_circuit2", "2"),
        ("heating_circuit3", "3"),
        ("heating_circuit4", "4"),
        ("heating_circuit5", "5"),
    )
    for old_name, new_key in WEBIF_HZ_UID_MAPPINGS
)

WEBIF_HEAT_PUMP_UID_MIGRATIONS: tuple[OldModbusItem, ...] = (
    OldModbusItem(name="Betrieb", new_key="webif_heat_pump_operating_mode"),
    OldModbusItem(name="Störmeldung", new_key="webif_heat_pump_fault_message"),
    OldModbusItem(
        name="Warmwassertemperatur",
        new_key="webif_heat_pump_domestic_hot_water_temperature",
    ),
    OldModbusItem(
        name="Leistungsanforderung",
        new_key="webif_heat_pump_power_request",
    ),
    OldModbusItem(
        name="Solltemperatur",
        new_key="webif_heat_pump_target_temperature",
    ),
    OldModbusItem(name="Anforderung", new_key="webif_heat_pump_request"),
    OldModbusItem(
        name="Schaltdifferenz dynamisch",
        new_key="webif_heat_pump_dynamic_switching_difference",
    ),
    OldModbusItem(
        name="Vorlauftemperatur",
        new_key="webif_heat_pump_flow_temperature",
    ),
    OldModbusItem(
        name="Rücklauftemperatur",
        new_key="webif_heat_pump_return_temperature",
    ),
    OldModbusItem(
        name="Drehzahl Pumpe M1",
        new_key="webif_heat_pump_pump_m1_speed",
    ),
    OldModbusItem(name="Volumenstrom", new_key="webif_heat_pump_volume_flow"),
    OldModbusItem(
        name="Stellung Umschaltventil",
        new_key="webif_heat_pump_diverter_valve_position",
    ),
    OldModbusItem(
        name="Version WWP-SG",
        new_key="webif_heat_pump_wwp_sg_version",
    ),
    OldModbusItem(
        name="Version WWP-EC WBB",
        new_key="webif_heat_pump_wwp_ec_wbb_version",
    ),
    OldModbusItem(name="Soll Leistung", new_key="webif_heat_pump_target_power"),
    OldModbusItem(name="Ist Leistung", new_key="webif_heat_pump_actual_power"),
    OldModbusItem(
        name="Expansionsventil AG Eintr",
        new_key="webif_heat_pump_expansion_valve_outdoor_unit_inlet",
    ),
    OldModbusItem(
        name="Luftansaugtemperatur",
        new_key="webif_heat_pump_air_intake_temperature",
    ),
    OldModbusItem(
        name="Wärmetauscher AG Austrit",
        new_key="webif_heat_pump_heat_exchanger_outdoor_unit_outlet_temperature",
    ),
    OldModbusItem(
        name="Verdichtersauggastemp.",
        new_key="webif_heat_pump_compressor_suction_gas_temperature",
    ),
    OldModbusItem(
        name="EVI Sauggastemperatur",
        new_key="webif_heat_pump_evi_suction_gas_temperature",
    ),
    OldModbusItem(
        name="Kältemittel IG Austritt",
        new_key="webif_heat_pump_refrigerant_indoor_unit_outlet_temperature",
    ),
    OldModbusItem(
        name="Ölsumpftemperatur",
        new_key="webif_heat_pump_oil_sump_temperature",
    ),
    OldModbusItem(
        name="Druckgastemperatur",
        new_key="webif_heat_pump_discharge_gas_temperature",
    ),
    OldModbusItem(name="Niederdruck", new_key="webif_heat_pump_low_pressure"),
    OldModbusItem(
        name="Verdampfungstemperatur",
        new_key="webif_heat_pump_evaporation_temperature",
    ),
    OldModbusItem(name="Hochdruck", new_key="webif_heat_pump_high_pressure"),
    OldModbusItem(
        name="Kondensationstemperatur",
        new_key="webif_heat_pump_condensation_temperature",
    ),
    OldModbusItem(name="Mitteldruck", new_key="webif_heat_pump_medium_pressure"),
    OldModbusItem(
        name="Sättigungstemperatur EVI",
        new_key="webif_heat_pump_evi_saturation_temperature",
    ),
    OldModbusItem(
        name="Überhitzung Heizen",
        new_key="webif_heat_pump_heating_superheat",
    ),
    OldModbusItem(
        name="Öffnungsgrad EXV Heizen",
        new_key="webif_heat_pump_heating_exv_opening",
    ),
    OldModbusItem(
        name="Überhitzung Verdichter",
        new_key="webif_heat_pump_compressor_superheat",
    ),
    OldModbusItem(
        name="Öffnungsgrad EXV Kühlen",
        new_key="webif_heat_pump_cooling_exv_opening",
    ),
    OldModbusItem(
        name="Überhitzung EVI",
        new_key="webif_heat_pump_evi_superheat",
    ),
    OldModbusItem(
        name="Öffnungsgrad EVI",
        new_key="webif_heat_pump_evi_opening",
    ),
    OldModbusItem(
        name="Betriebsstd. Verdichter",
        new_key="webif_heat_pump_compressor_operating_hours",
    ),
    OldModbusItem(
        name="Schaltspiele Verdichter",
        new_key="webif_heat_pump_compressor_switching_cycles",
    ),
    OldModbusItem(
        name="Schaltspiele Abtauen",
        new_key="webif_heat_pump_defrost_switching_cycles",
    ),
    OldModbusItem(name="Verdichter", new_key="webif_heat_pump_compressor"),
    OldModbusItem(
        name="Außengerät Variante",
        new_key="webif_heat_pump_outdoor_unit_variant",
    ),
)

WEBIF_SECOND_HEAT_SOURCE_UID_MIGRATIONS: tuple[OldModbusItem, ...] = (
    OldModbusItem(name="Status", new_key="webif_electric_heater_status"),
    OldModbusItem(
        name="Status E-Heizung 1",
        new_key="webif_electric_heater_electric_heater_1_status",
    ),
    OldModbusItem(
        name="Status E-Heizung 2",
        new_key="webif_electric_heater_electric_heater_2_status",
    ),
    OldModbusItem(
        name="Betriebsstunden E1",
        new_key="webif_electric_heater_electric_heater_1_operating_hours",
    ),
    OldModbusItem(
        name="Betriebsstunden E2",
        new_key="webif_electric_heater_electric_heater_2_operating_hours",
    ),
    OldModbusItem(
        name="Schaltspiele E1",
        new_key="webif_electric_heater_electric_heater_1_switching_cycles",
    ),
    OldModbusItem(
        name="Schaltspiele E2",
        new_key="webif_electric_heater_electric_heater_2_switching_cycles",
    ),
)

WEBIF_STATISTICS_UID_MIGRATIONS: tuple[OldModbusItem, ...] = (
    OldModbusItem(
        name="th. Energie Heizen Tag",
        new_key="webif_statistics_thermal_energy_heating_day",
    ),
    OldModbusItem(
        name="th. Energie WW Tag",
        new_key="webif_statistics_thermal_energy_dhw_day",
    ),
    OldModbusItem(
        name="th. Energie gesamt Tag",
        new_key="webif_statistics_thermal_energy_total_day",
    ),
    OldModbusItem(
        name="elektrische Energie Tag",
        new_key="webif_statistics_electrical_energy_day",
    ),
    OldModbusItem(
        name="th. Energie Heizen Monat",
        new_key="webif_statistics_thermal_energy_heating_month",
    ),
    OldModbusItem(
        name="th. Energie WW Monat",
        new_key="webif_statistics_thermal_energy_dhw_month",
    ),
    OldModbusItem(
        name="th. Energie gesamt Monat",
        new_key="webif_statistics_thermal_energy_total_month",
    ),
    OldModbusItem(
        name="elektrische Energie Monat",
        new_key="webif_statistics_electrical_energy_month",
    ),
    OldModbusItem(
        name="th. Energie Heizen Jahr",
        new_key="webif_statistics_thermal_energy_heating_year",
    ),
    OldModbusItem(
        name="th. Energie WW Jahr",
        new_key="webif_statistics_thermal_energy_dhw_year",
    ),
    OldModbusItem(
        name="th. Energie gesamt Jahr",
        new_key="webif_statistics_thermal_energy_total_year",
    ),
    OldModbusItem(
        name="elektrische Energie Jahr",
        new_key="webif_statistics_electrical_energy_year",
    ),
)

WEBIF_UID_MIGRATIONS: tuple[OldModbusItem, ...] = (
    WEBIF_HEATING_CIRCUIT_UID_MIGRATIONS
    + WEBIF_HEAT_PUMP_UID_MIGRATIONS
    + WEBIF_SECOND_HEAT_SOURCE_UID_MIGRATIONS
    + WEBIF_STATISTICS_UID_MIGRATIONS
)

MIGRATION = (
    OLD_MODBUS_SYS_ITEMS
    + HEAT_PUMP_UID_MIGRATIONS
    + HEATING_CIRCUIT_UID_MIGRATIONS
    + DOMESTIC_HOT_WATER_UID_MIGRATIONS
    + SECOND_HEAT_SOURCE_UID_MIGRATIONS
    + STATISTICS_UID_MIGRATIONS
    + IO_UID_MIGRATIONS
    + CALCULATED_UID_MIGRATIONS
    + WEBIF_UID_MIGRATIONS
)


DELETIONS = (
    "WW_Konfiguration",
    "HZ_Konfiguration",
    "Konf. Eingang SGR1",
    "Konf. Eingang SGR2",
    "Konf. Ausgang H1.2",
    "Konf. Ausgang  H1.3",
    "Konf. Ausgang  H1.4",
    "Konf. Ausgang  H1.5",
    "Konf. Eingang DE1",
    "Konf. Eingang DE2",
    "W2_Konfiguration",
    "Konfiguration EP1",
    "Konfiguration EP2",
    "Konfiguration",
    "Ruhemodus",
    "Pumpe Einschaltart",
    "Sollwert Pumpe Leistung Heizen",
    "Sollwert Pumpe Leistung Kühlen",
    "Sollwert Pumpe Leistung Warmwasser",
    "Sollwert Pumpe Leistung Abtaubetrieb",
    "Sollwert Volumenstrom Heizen",
    "Sollwert Volumenstrom Kühlen",
    "Sollwert Volumenstrom Warmwasser",
)


@dataclass(frozen=True)
class DeviceMigration:
    """Device migration."""

    old_device: str
    report_name: str


DEVICE_MIGRATIONS = (
    DeviceMigration(DeviceConstants.SYS, "system"),
    DeviceMigration(DeviceConstants.WP, "heat_pump"),
    DeviceMigration(DeviceConstants.WW, "domestic_hot_water"),
    DeviceMigration(DeviceConstants.HZ, "heating_circuit"),
    DeviceMigration(DeviceConstants.HZ2, "heating_circuit2"),
    DeviceMigration(DeviceConstants.HZ3, "heating_circuit3"),
    DeviceMigration(DeviceConstants.HZ4, "heating_circuit4"),
    DeviceMigration(DeviceConstants.HZ5, "heating_circuit5"),
    DeviceMigration(DeviceConstants.W2, "second_heat_source"),
    DeviceMigration(DeviceConstants.ST, "statistics"),
    DeviceMigration(DeviceConstants.IO, "io"),
    DeviceMigration(DeviceConstants.WIH, "webif_heating_circuit"),
    DeviceMigration(DeviceConstants.WIW, "webif_heat_pump"),
    DeviceMigration(DeviceConstants.WI2W, "webif_electric_heater"),
    DeviceMigration(DeviceConstants.WIS, "webif_statistics"),
)


def remove_heating_circuit_entities(
    config_entry: MyConfigEntry, hass: HomeAssistant
) -> tuple[str, ...]:
    """Return entities for inactive heating circuits."""

    deletions: list[str] = []

    if config_entry.data.get(CONF.HK2) is False:
        deletions.extend(f"{old_name}2" for old_name, _new_key in HZ_UID_MAPPINGS)

    if config_entry.data.get(CONF.HK3) is False:
        deletions.extend(f"{old_name}3" for old_name, _new_key in HZ_UID_MAPPINGS)

    if config_entry.data.get(CONF.HK4) is False:
        deletions.extend(f"{old_name}4" for old_name, _new_key in HZ_UID_MAPPINGS)

    if config_entry.data.get(CONF.HK5) is False:
        deletions.extend(f"{old_name}5" for old_name, _new_key in HZ_UID_MAPPINGS)

    return tuple(deletions)


def cleanup_heat_pump_layout_entities(
    config_entry: MyConfigEntry,
    hass: HomeAssistant,
    layout: PumpLayout,
) -> None:
    """Remove heat pump entities belonging to other register layouts."""
    mac = config_entry.data.get(CONF.MAC)
    if not mac:
        return

    def _entity_key(description: EntityDescription) -> tuple[str, str]:
        if isinstance(description, NumberDescription):
            domain = "number"
        elif isinstance(description, SelectDescription):
            domain = "select"
        else:
            domain = "sensor"
        return (domain, f"{mac}_{description.report_name}_{description.key}")

    all_layout_entities = {
        _entity_key(desc)
        for candidate in PumpLayout
        for desc in heat_pump_entities(candidate)
    }
    active_entities = {_entity_key(desc) for desc in heat_pump_entities(layout)}
    stale_entities = all_layout_entities - active_entities

    entity_registry = er.async_get(hass)
    for entity in list(
        entity_registry.entities.get_entries_for_config_entry_id(config_entry.entry_id)
    ):
        if (entity.domain, entity.unique_id) in stale_entities:
            _LOGGER.info(
                "Removing entity not part of layout %s: %s (%s)",
                layout.name,
                entity.entity_id,
                entity.unique_id,
            )
            entity_registry.async_remove(entity.entity_id)


def active_subsystems(config_entry: MyConfigEntry) -> tuple[set[str], set[str]]:
    """Return active and disabled subsystem suffixes for a config entry."""
    active: set[str] = {
        "system",
        "heat_pump",
        "heating_circuit",
        "domestic_hot_water",
        "second_heat_source",
        "statistics",
        "io",
    }
    disabled: set[str] = set()

    for conf_key, subsystem in (
        (CONF.HK2, "heating_circuit2"),
        (CONF.HK3, "heating_circuit3"),
        (CONF.HK4, "heating_circuit4"),
        (CONF.HK5, "heating_circuit5"),
    ):
        if config_entry.data.get(conf_key, False) is True:
            active.add(subsystem)
        else:
            disabled.add(subsystem)

    webif_enabled = config_entry.data.get(CONF.CB_WEBIF, False) is True
    for conf_key, subsystem in (
        (CONF.CB_WEBIF_HK1, "webif_heating_circuit"),
        (CONF.CB_WEBIF_HK2, "webif_heating_circuit2"),
        (CONF.CB_WEBIF_HK3, "webif_heating_circuit3"),
        (CONF.CB_WEBIF_HK4, "webif_heating_circuit4"),
        (CONF.CB_WEBIF_HK5, "webif_heating_circuit5"),
        (CONF.CB_WEBIF_WP, "webif_heat_pump"),
        (CONF.CB_WEBIF_2WEZ, "webif_electric_heater"),
        (CONF.CB_WEBIF_SATISTICS, "webif_statistics"),
    ):
        if webif_enabled and config_entry.data.get(conf_key, False) is True:
            active.add(subsystem)
        else:
            disabled.add(subsystem)

    return active, disabled


def cleanup_disabled_entities(
    config_entry: MyConfigEntry,
    hass: HomeAssistant,
) -> None:
    """Remove entities and devices for disabled HK2-HK5 and WebIF subsystems."""
    mac = config_entry.data.get(CONF.MAC)
    if not mac or mac == MAC_PLACEHOLDER:
        return

    _, disabled = active_subsystems(config_entry)
    if not disabled:
        return

    disabled_prefixes = tuple(f"{mac}_{subsystem}_" for subsystem in disabled)
    disabled_identifiers = {
        (CONST.DOMAIN, f"{mac}_{subsystem}") for subsystem in disabled
    }

    entity_registry = er.async_get(hass)
    for entity in list(
        entity_registry.entities.get_entries_for_config_entry_id(config_entry.entry_id)
    ):
        if entity.unique_id.startswith(disabled_prefixes):
            _LOGGER.info(
                "Removing disabled subsystem entity: %s (%s)",
                entity.entity_id,
                entity.unique_id,
            )
            entity_registry.async_remove(entity.entity_id)

    dev_registry = dr.async_get(hass)
    for device in list(
        dr.async_entries_for_config_entry(dev_registry, config_entry.entry_id)
    ):
        if any(ident in disabled_identifiers for ident in device.identifiers):
            _LOGGER.info(
                "Removing disabled subsystem device: %s (%s)",
                device.id,
                device.identifiers,
            )
            dev_registry.async_remove_device(device.id)
