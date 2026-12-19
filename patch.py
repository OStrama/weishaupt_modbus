"""Apply V2 pre-release fixes for constant temperature params and WebIF reconfigure."""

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

    # 1. Add CONST_TEMP_COOLING to params.py
    params_path = base / "modbus" / "descriptions" / "params.py"
    replace_once(
        params_path,
        """CONST_TEMP_HEATING = NumberParams(
    device_class=NumberDeviceClass.TEMPERATURE,
    native_min_value=30,
    native_max_value=60,
    native_step=0.5,
    native_unit_of_measurement=UnitOfTemperature.CELSIUS,
)""",
        """CONST_TEMP_HEATING = NumberParams(
    device_class=NumberDeviceClass.TEMPERATURE,
    native_min_value=30,
    native_max_value=60,
    native_step=0.5,
    native_unit_of_measurement=UnitOfTemperature.CELSIUS,
)

CONST_TEMP_COOLING = NumberParams(
    device_class=NumberDeviceClass.TEMPERATURE,
    native_min_value=16,
    native_max_value=28,
    native_step=0.5,
    native_unit_of_measurement=UnitOfTemperature.CELSIUS,
)""",
    )

    # 2. Use CONST_TEMP_HEATING and CONST_TEMP_COOLING in heating_circuit.py
    hc_path = base / "modbus" / "descriptions" / "heating_circuit.py"
    replace_once(
        hc_path,
        """from .params import (
    EMPTY,
    HEATING_CURVE,
    HUMIDITY,
    ROOM_TEMP_COMFORT,
    ROOM_TEMP_LOW,
    ROOM_TEMP_NORMAL,
    ROOM_TEMPERATURE,
    SUMMER_WINTER_SWITCH_TEMPERATURE,
    TEMPERATURE,
)""",
        """from .params import (
    CONST_TEMP_COOLING,
    CONST_TEMP_HEATING,
    EMPTY,
    HEATING_CURVE,
    HUMIDITY,
    ROOM_TEMP_COMFORT,
    ROOM_TEMP_LOW,
    ROOM_TEMP_NORMAL,
    SUMMER_WINTER_SWITCH_TEMPERATURE,
    TEMPERATURE,
)""",
    )
    replace_once(
        hc_path,
        """        NumberDescription(
            key="constant_heating_temperature",
            params=ROOM_TEMPERATURE,""",
        """        NumberDescription(
            key="constant_heating_temperature",
            params=CONST_TEMP_HEATING,""",
    )
    replace_once(
        hc_path,
        """        NumberDescription(
            key="constant_heating_lowering_temperature",
            params=ROOM_TEMPERATURE,""",
        """        NumberDescription(
            key="constant_heating_lowering_temperature",
            params=CONST_TEMP_HEATING,""",
    )
    replace_once(
        hc_path,
        """        NumberDescription(
            key="constant_cooling_temperature",
            params=ROOM_TEMPERATURE,""",
        """        NumberDescription(
            key="constant_cooling_temperature",
            params=CONST_TEMP_COOLING,""",
    )

    # 3. Remove dead WebIF pop loop in config_flow.py and document intent
    cf_path = base / "config_flow.py"
    replace_once(
        cf_path,
        """                # If CB_WEBIF is false, clear any stale WebIF settings
                # from stored data.
                for key in [
                    CONF.CB_WEBIF_MOCKUP_DATA,
                    CONF.USERNAME,
                    CONF.PASSWORD,
                    CONF.WEBIF_TOKEN,
                    CONF.CB_WEBIF_HK1,
                    CONF.CB_WEBIF_HK2,
                    CONF.CB_WEBIF_HK3,
                    CONF.CB_WEBIF_HK4,
                    CONF.CB_WEBIF_HK5,
                    CONF.CB_WEBIF_WP,
                    CONF.CB_WEBIF_2WEZ,
                    CONF.CB_WEBIF_SATISTICS,
                ]:
                    self._stored_data.pop(key, None)

                return self.async_update_and_abort(""",
        """                # Keep existing WebIF settings when disabled so re-enabling
                # WebIF later does not require re-entering credentials/options.
                return self.async_update_and_abort(""",
    )

    print("Done.")


if __name__ == "__main__":
    main()
