"""Constants for Weishaupt modbus integration."""

from dataclasses import dataclass
from datetime import timedelta

from homeassistant.const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_PREFIX,
    CONF_USERNAME,
)

MAC_PLACEHOLDER = "CHANGEME"


@dataclass(frozen=True)
class ConfConstants:
    """Constants used for configuration."""

    HOST: str = CONF_HOST
    PORT: str = CONF_PORT
    MAC: str = "mac"
    MODEL: str = "heat_pump_model"
    FIRMWARE: str = "controller_firmware"
    KENNFELD_FILE: str = "Kennfeld-File"
    HK2: str = "Heizkreis 2"
    HK3: str = "Heizkreis 3"
    HK4: str = "Heizkreis 4"
    HK5: str = "Heizkreis 5"
    CB_WEBIF: str = "enable-webif"
    PASSWORD: str = CONF_PASSWORD
    USERNAME: str = CONF_USERNAME
    WEBIF_TOKEN: str = "Web-IF-Token"
    CB_WEBIF_MOCKUP_DATA: str = "Use-Mockup-Data"
    CB_WEBIF_HK1: str = "Poll Heizkreis 1"
    CB_WEBIF_HK2: str = "Poll Heizkreis 2"
    CB_WEBIF_HK3: str = "Poll Heizkreis 3"
    CB_WEBIF_HK4: str = "Poll Heizkreis 4"
    CB_WEBIF_HK5: str = "Poll Heizkreis 5"
    CB_WEBIF_WP: str = "Poll Wärmepumpe"
    CB_WEBIF_2WEZ: str = "Poll 2. Wärmeerzeuger"
    CB_WEBIF_SATISTICS: str = "Poll Statistik"
    UID_MIGRATION: str = "entity_uid_migration"
    PREFIX: str = CONF_PREFIX
    DEVICE_POSTFIX: str = "Device-Postfix"
    NAME_DEVICE_PREFIX: str = "Name-Device-Prefix"
    NAME_TOPIC_PREFIX: str = "Name-Topic-Prefix"


CONF = ConfConstants()


@dataclass(frozen=True)
class MainConstants:
    """Main constants."""

    DOMAIN: str = "weishaupt_modbus"
    SCAN_INTERVAL: timedelta = timedelta(seconds=10)
    # Options-flow key and bounds for the Modbus poll interval.
    # Below 5 seconds polls can overlap on controllers with many circuits.
    OPTION_SCAN_INTERVAL: str = "scan_interval"
    SCAN_INTERVAL_MIN_SECONDS: int = 5
    SCAN_INTERVAL_MAX_SECONDS: int = 600
    UNIQUE_ID: str = "unique_id"
    APPID: int = 100
    DEF_KENNFELDFILE: str = "weishaupt_wbb_kennfeld.json"
    DEF_PREFIX: str = "weishaupt_wbb"


CONST = MainConstants()


@dataclass(frozen=True)
class FormatConstants:
    """Format constants."""

    TEMPERATURE = "temperature"
    PERCENTAGE = "percentage"
    NUMBER = "number"
    STATUS = "status"
    UNKNOWN = "unknown"
    TEXT = "text"


FORMATS = FormatConstants()


@dataclass(frozen=True)
class TypeConstants:
    """Type constants."""

    SENSOR = "Sensor"
    SENSOR_CALC = "Sensor_Calc"
    SELECT = "Select"
    NUMBER = "Number"
    NUMBER_RO = "Number_RO"


TYPES = TypeConstants()


@dataclass(frozen=True)
class DeviceConstants:
    """Device constants."""

    SYS: str = "dev_system"
    WP: str = "dev_waermepumpe"
    WW: str = "dev_warmwasser"
    HZ: str = "dev_heizkreis"
    HZ2: str = "dev_heizkreis2"
    HZ3: str = "dev_heizkreis3"
    HZ4: str = "dev_heizkreis4"
    HZ5: str = "dev_heizkreis5"
    W2: str = "dev_waermeerzeuger2"
    ST: str = "dev_statistik"
    UK: str = "dev_unknown"
    IO: str = "dev_ein_aus"
    WIH: str = "Webif Info Heizkreis"
    WIW: str = "Webif Info Wärmepumpe"
    WI2W: str = "Webif 2. Wärmeerzeuger"
    WIS: str = "Webif Statistik"


DEVICES = DeviceConstants()


@dataclass(frozen=True)
class DeviceNameConstants:
    """Device name constants."""

    SYS: str = "WH System"
    WP: str = "WH Wärmepumpe"
    WW: str = "WH Warmwasser"
    HZ: str = "WH Heizkreis"
    HZ2: str = "WH Heizkreis2"
    HZ3: str = "WH Heizkreis3"
    HZ4: str = "WH Heizkreis4"
    HZ5: str = "WH Heizkreis5"
    W2: str = "WH 2. Wärmeerzeuger"
    ST: str = "WH Statistik"
    UK: str = "WH Unknown"
    IO: str = "WH Eingänge/Ausgänge"


DEVICENAMES = DeviceNameConstants()
