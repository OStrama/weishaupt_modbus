"""Config flow."""

import logging
from typing import Any, override

from aiofiles.os import scandir
from modbus_connection import ModbusConnectionError
import probatio
from probatio.validators import MacAddress

from homeassistant import config_entries, exceptions
from homeassistant.components.modbus.connection import ModbusConnection, ModbusTcpParams
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import format_mac
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from .const import CONF, CONST, MAC_PLACEHOLDER
from .firmware import normalize_firmware
from .kennfeld.kennfeld import get_filepath
from .profiles import AUTO, CPU_52_R14, MODEL_CURVES, UNKNOWN

_LOGGER = logging.getLogger(__name__)


async def build_kennfeld_list(hass: HomeAssistant) -> list[str]:
    """Browse integration directory for heat pump operation map ("kennfeld") files."""
    kennfelder: list[str] = []

    try:
        filepath = await hass.async_add_executor_job(get_filepath, hass)
        dir_iterator = await scandir(filepath)
        kennfelder.extend(
            item.name for item in dir_iterator if item.name.endswith("kennfeld.json")
        )
    except OSError:
        pass

    if not kennfelder:
        kennfelder.append("weishaupt_wbb_kennfeld.json")

    kennfelder.sort()
    return kennfelder


def validate_input(
    data: dict[str, Any],
    *,
    validate_mac: bool = True,
) -> dict[str, Any]:
    """Validate and normalize configuration input."""
    host = str(data.get(CONF.HOST, "")).strip()

    if not host:
        raise InvalidHost

    validated_data: dict[str, Any] = {
        CONF.HOST: host,
    }

    if (raw_port := data.get(CONF.PORT)) is not None:
        validated_data[CONF.PORT] = int(raw_port)

    if CONF.FIRMWARE in data:
        validated_data[CONF.FIRMWARE] = (
            normalize_firmware(data[CONF.FIRMWARE]) or UNKNOWN
        )

    if validate_mac:
        mac = str(data.get(CONF.MAC, "")).strip()
        MacAddress()(mac)
        validated_data[CONF.MAC] = format_mac(mac)

    return validated_data


class ConfigFlow(
    config_entries.ConfigFlow,
    domain=CONST.DOMAIN,
):  # pylint: disable=abstract-method
    """Class config flow."""

    VERSION = 9
    MINOR_VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Return the options flow for this entry."""
        return OptionsFlow()

    def __init__(self) -> None:
        """Initialize the flow."""
        self._stored_data: dict[str, Any] = {}
        self._reconfigure_entry: config_entries.ConfigEntry | None = None

    async def _build_core_schema(
        self,
        *,
        include_mac: bool = True,
    ) -> probatio.Schema:
        """Build the core configuration schema."""
        model = self._stored_data.get(CONF.MODEL, UNKNOWN)
        models = [UNKNOWN, *MODEL_CURVES]
        if model not in models:
            models.append(model)
        firmware = self._stored_data.get(CONF.FIRMWARE, UNKNOWN)
        versions = [UNKNOWN, CPU_52_R14]
        if firmware not in versions:
            versions.append(firmware)
        curve = self._stored_data.get(CONF.KENNFELD_FILE) or AUTO
        curves = [AUTO, *await build_kennfeld_list(self.hass)]
        if curve not in curves:
            curves.append(curve)

        return probatio.Schema(
            schema={
                probatio.Required(
                    schema=CONF.HOST,
                    default=self._stored_data.get(CONF.HOST, ""),
                ): TextSelector(),
                **(
                    {
                        probatio.Required(
                            schema=CONF.MAC,
                            default=self._stored_data.get(CONF.MAC, ""),
                        ): MacAddress()
                    }
                    if include_mac
                    else {}
                ),
                probatio.Optional(
                    schema=CONF.PORT,
                    default=self._stored_data.get(CONF.PORT, 502),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=1,
                        max=65535,
                        mode=NumberSelectorMode.BOX,
                    )
                ),
                probatio.Optional(CONF.MODEL, default=model): SelectSelector(
                    SelectSelectorConfig(
                        options=models,
                        translation_key="model",
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                probatio.Optional(CONF.FIRMWARE, default=firmware): SelectSelector(
                    SelectSelectorConfig(
                        options=versions,
                        custom_value=True,
                        translation_key="firmware",
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                probatio.Optional(CONF.KENNFELD_FILE, default=curve): SelectSelector(
                    SelectSelectorConfig(
                        options=curves,
                        translation_key="kennfeld",
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                probatio.Optional(
                    schema=CONF.HK2,
                    default=self._stored_data.get(CONF.HK2, False),
                ): BooleanSelector(),
                probatio.Optional(
                    schema=CONF.HK3,
                    default=self._stored_data.get(CONF.HK3, False),
                ): BooleanSelector(),
                probatio.Optional(
                    schema=CONF.HK4,
                    default=self._stored_data.get(CONF.HK4, False),
                ): BooleanSelector(),
                probatio.Optional(
                    schema=CONF.HK5,
                    default=self._stored_data.get(CONF.HK5, False),
                ): BooleanSelector(),
                probatio.Optional(
                    schema=CONF.CB_WEBIF,
                    default=self._stored_data.get(CONF.CB_WEBIF, False),
                ): BooleanSelector(),
            }
        )

    def _build_webif_schema(self) -> probatio.Schema:
        """Build the WebIF configuration schema."""
        return probatio.Schema(
            schema={
                probatio.Optional(
                    schema=CONF.CB_WEBIF_MOCKUP_DATA,
                    default=self._stored_data.get(CONF.CB_WEBIF_MOCKUP_DATA, False),
                ): BooleanSelector(),
                probatio.Optional(
                    schema=CONF.USERNAME,
                    default=self._stored_data.get(CONF.USERNAME, ""),
                ): TextSelector(),
                probatio.Optional(
                    schema=CONF.PASSWORD,
                    default=self._stored_data.get(CONF.PASSWORD, ""),
                ): TextSelector(),
                probatio.Optional(
                    schema=CONF.WEBIF_TOKEN,
                    default=self._stored_data.get(CONF.WEBIF_TOKEN, ""),
                ): TextSelector(),
                probatio.Optional(
                    schema=CONF.CB_WEBIF_HK1,
                    default=self._stored_data.get(CONF.CB_WEBIF_HK1, False),
                ): BooleanSelector(),
                probatio.Optional(
                    schema=CONF.CB_WEBIF_HK2,
                    default=self._stored_data.get(CONF.CB_WEBIF_HK2, False),
                ): BooleanSelector(),
                probatio.Optional(
                    schema=CONF.CB_WEBIF_HK3,
                    default=self._stored_data.get(CONF.CB_WEBIF_HK3, False),
                ): BooleanSelector(),
                probatio.Optional(
                    schema=CONF.CB_WEBIF_HK4,
                    default=self._stored_data.get(CONF.CB_WEBIF_HK4, False),
                ): BooleanSelector(),
                probatio.Optional(
                    schema=CONF.CB_WEBIF_HK5,
                    default=self._stored_data.get(CONF.CB_WEBIF_HK5, False),
                ): BooleanSelector(),
                probatio.Optional(
                    schema=CONF.CB_WEBIF_WP,
                    default=self._stored_data.get(CONF.CB_WEBIF_WP, False),
                ): BooleanSelector(),
                probatio.Optional(
                    schema=CONF.CB_WEBIF_2WEZ,
                    default=self._stored_data.get(CONF.CB_WEBIF_2WEZ, False),
                ): BooleanSelector(),
                probatio.Optional(
                    schema=CONF.CB_WEBIF_SATISTICS,
                    default=self._stored_data.get(CONF.CB_WEBIF_SATISTICS, False),
                ): BooleanSelector(),
            }
        )

    @override
    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Step 1: Core configuration setup."""
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                validated_data = validate_input(user_input)

                self._stored_data.update(user_input)
                self._stored_data.update(validated_data)

            except InvalidHost:
                errors["base"] = "invalid_host"
            except probatio.MacAddressInvalid:
                errors[CONF.MAC] = "invalid_mac"
            else:
                await self.async_set_unique_id(validated_data[CONF.MAC])
                self._abort_if_unique_id_configured()

                try:
                    await check_modbus_connection(
                        validated_data[CONF.HOST],
                        validated_data.get(CONF.PORT, 502),
                    )

                    if user_input.get(CONF.CB_WEBIF):
                        return await self.async_step_webif()

                    return self.async_create_entry(
                        title=self._stored_data[CONF.HOST],
                        data=self._stored_data,
                    )

                except ConnectionFailed:
                    errors["base"] = "cannot_connect"
                except Exception:
                    _LOGGER.exception("Unexpected error during configuration")
                    errors["base"] = "unknown"
        schema_page1 = await self._build_core_schema()

        return self.async_show_form(
            step_id="user",
            data_schema=schema_page1,
            errors=errors,
        )

    async def async_step_webif(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Step 2: Experimental Web Interface setup."""
        if user_input is not None:
            self._stored_data.update(user_input)

            # If we are in a reconfigure flow, finalize the updates
            if self._reconfigure_entry:
                return self.async_update_and_abort(
                    entry=self._reconfigure_entry,
                    title=self._stored_data[CONF.HOST],
                    data_updates=self._stored_data,
                    unique_id=self._stored_data.get(CONF.MAC)
                    or self._reconfigure_entry.unique_id,
                )

            # Standard creation path
            return self.async_create_entry(
                title=self._stored_data[CONF.HOST],
                data=self._stored_data,
            )

        schema_page2 = self._build_webif_schema()

        return self.async_show_form(
            step_id="webif",
            data_schema=schema_page2,
            errors={},
        )

    async def async_step_reconfigure(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Trigger a reconfiguration flow."""
        errors: dict[str, str] = {}
        self._reconfigure_entry = self._get_reconfigure_entry()

        entry_mac = self._reconfigure_entry.data.get(CONF.MAC)
        needs_mac = not entry_mac or entry_mac == MAC_PLACEHOLDER

        # Pre-seed internal state dictionary with the current saved entry data.
        if not self._stored_data:
            self._stored_data.update(self._reconfigure_entry.data)
            if needs_mac:
                self._stored_data.pop(CONF.MAC, None)

        if user_input is not None:
            try:
                validated_data = validate_input(
                    user_input,
                    validate_mac=needs_mac,
                )

                # Build the prospective configuration without modifying the
                # current stored data until the connection test succeeds.
                test_data = {
                    **self._stored_data,
                    **user_input,
                    **validated_data,
                }

                await check_modbus_connection(
                    test_data[CONF.HOST],
                    test_data.get(CONF.PORT, 502),
                )

                if needs_mac:
                    await self.async_set_unique_id(validated_data[CONF.MAC])
                    self._abort_if_unique_id_configured()

                self._stored_data.update(test_data)

                # Route to WebIF step if it was activated (or kept active).
                if self._stored_data.get(CONF.CB_WEBIF):
                    return await self.async_step_webif()

                # Keep existing WebIF settings when disabled so re-enabling
                # WebIF later does not require re-entering credentials/options.
                return self.async_update_and_abort(
                    entry=self._reconfigure_entry,
                    title=self._stored_data[CONF.HOST],
                    data_updates=self._stored_data,
                    unique_id=self._stored_data.get(CONF.MAC)
                    or self._reconfigure_entry.unique_id,
                )

            except InvalidHost:
                errors["base"] = "invalid_host"
            except ConnectionFailed:
                errors["base"] = "cannot_connect"
            except probatio.MacAddressInvalid:
                errors[CONF.MAC] = "invalid_mac"
            except Exception:
                _LOGGER.exception("Unexpected error during reconfiguration")
                errors["base"] = "unknown"

        schema_reconfigure = await self._build_core_schema(include_mac=needs_mac)

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=schema_reconfigure,
            errors=errors,
            description_placeholders={
                CONF.HOST: "myhostname",
            },
        )


class OptionsFlow(config_entries.OptionsFlow):
    """Runtime settings stored in entry.options."""

    async def async_step_init(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Show and save the poll interval option."""
        if user_input is not None:
            interval = int(user_input[CONST.OPTION_SCAN_INTERVAL])
            return self.async_create_entry(data={CONST.OPTION_SCAN_INTERVAL: interval})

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


async def check_modbus_connection(host: str, port: int) -> bool:
    """Test the connection to the Weishaupt heat pump."""
    params = ModbusTcpParams(
        host=host,
        port=port,
    )

    connection = ModbusConnection(params)

    try:
        await connection.connect()
    except (OSError, TimeoutError, ModbusConnectionError) as err:
        raise ConnectionFailed from err
    finally:
        await connection.close()

    return True


class InvalidHost(exceptions.HomeAssistantError):
    """Error to indicate there is an invalid hostname."""


class ConnectionFailed(exceptions.HomeAssistantError):
    """Error to indicate there is a connection failure."""
