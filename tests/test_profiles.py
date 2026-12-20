"""Model selection, upgrade behaviour and real Kennfeld files."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from modbus_connection.mock import MockModbusConnection, MockModbusUnit
import pytest
from weishaupt_modbus_client import Weishaupt

from custom_components.weishaupt_modbus.const import CONF, CONST
from custom_components.weishaupt_modbus.kennfeld.kennfeld import PowerMap
from custom_components.weishaupt_modbus.migrate_helpers import (
    cleanup_heat_pump_layout_entities,
)
from custom_components.weishaupt_modbus.modbus.descriptions.all import get_entities
from custom_components.weishaupt_modbus.modbus.descriptions.description import (
    SensorDescription,
)
from custom_components.weishaupt_modbus.modbus.descriptions.heat_pump import (
    _heat_pump_config,
)
from custom_components.weishaupt_modbus.modbus.entities import WeishauptSensor
from custom_components.weishaupt_modbus.profiles import (
    AUTO,
    CPU_52_R14,
    UNKNOWN,
    WSB_8,
    PumpLayout,
    kennfeld_file,
    pump_layout,
)
from homeassistant.config_entries import SOURCE_RECONFIGURE, SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType


@pytest.fixture
def isolated_config_dir(
    hass: HomeAssistant,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Path:
    """Keep PowerMap file writes out of tests/testing_config."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))
    return tmp_path


@pytest.mark.usefixtures("isolated_config_dir")
@pytest.mark.parametrize(
    ("model", "filename", "watts"),
    [
        ("WSB 6-A-RME-AI", "weishaupt_wsb6_kennfeld.json", 5600),
        ("WSB 8-A-RME-AI", "weishaupt_wsb8_armea_kennfeld.json", 6500),
        ("WSB 12-A-RMD-AI", "weishaupt_wsb12_kennfeld.json", 9880),
        ("WSB 15-A-RMD-AI", "weishaupt_wsb15_armd_kennfeld.json", 12730),
        ("WBB 12", "weishaupt_wbb12_kennfeld.json", 9625),
        ("WBB 20", "weishaupt_wbb20_kennfeld.json", 16517),
    ],
)
async def test_automatic_map(
    hass: HomeAssistant, model: str, filename: str, watts: int
) -> None:
    """Check the bundled map's reference point at A0/W35."""
    data = {CONF.MODEL: model, CONF.KENNFELD_FILE: AUTO}
    assert kennfeld_file(data) == filename
    power = PowerMap(MagicMock(data=data), hass)
    await power.initialize()
    assert power.map(0, 350) == watts


@pytest.mark.usefixtures("isolated_config_dir")
async def test_manual_map_and_device_details(hass: HomeAssistant) -> None:
    """Observe the saved WSB 8 choice, override it, and switch back to automatic."""
    data = {
        CONF.MAC: "example",
        CONF.MODEL: WSB_8,
        CONF.FIRMWARE: CPU_52_R14,
        CONF.KENNFELD_FILE: "weishaupt_wsb8_kennfeld.json",
    }
    entry = MagicMock(data=data)
    power = PowerMap(entry, hass)
    await power.initialize()
    assert power.map(0, 350) == 6450
    data[CONF.KENNFELD_FILE] = AUTO
    await power.initialize()
    assert power.map(0, 350) == 6500
    entry.runtime_data = SimpleNamespace(powermap=power)
    description = next(
        e
        for e in get_entities(entry)
        if isinstance(e, SensorDescription) and e.key == "thermal_power"
    )
    sensor = WeishauptSensor(MagicMock(), description, entry)
    assert sensor.device_info.model == WSB_8
    assert sensor.device_info.sw_version == CPU_52_R14
    assert sensor.extra_state_attributes is not None
    assert (
        sensor.extra_state_attributes["kennfeld_file"]
        == "weishaupt_wsb8_armea_kennfeld.json"
    )
    assert sensor.unique_id == "example_heat_pump_thermal_power"


@pytest.mark.parametrize(
    "model", [UNKNOWN, "WSB 8-B", "WSB 10-A-RME-AI", "WSB 18-A-RMD-AI"]
)
async def test_unmatched_model(hass: HomeAssistant, model: str) -> None:
    """Keep raw measurements and controller COP independent of the curve."""
    entry = MagicMock(data={CONF.MODEL: model, CONF.MAC: "example"})
    power = PowerMap(entry, hass)
    await power.initialize()
    assert kennfeld_file(entry.data) is None
    assert power.map(0, 350) is None
    entry.runtime_data = SimpleNamespace(powermap=power)
    coordinator = MagicMock(
        last_update_success=True,
        data=SimpleNamespace(
            updated={"heat_pump_input", "system_input", "statistics_input"}
        ),
        device=SimpleNamespace(
            heat_pump_input=SimpleNamespace(flow_temperature=35, power_request=60),
            system_input=SimpleNamespace(intake_temperature=0),
            statistics_input=SimpleNamespace(monthly_cop=3.45),
        ),
    )
    sensors = {
        item.key: WeishauptSensor(coordinator, item, entry)
        for item in get_entities(entry)
        if isinstance(item, SensorDescription)
        and (item.report_name, item.key)
        in {
            ("heat_pump", "thermal_power"),
            ("statistics", "monthly_cop"),
            ("heat_pump", "flow_temperature"),
        }
    }
    assert not sensors["thermal_power"].available
    assert sensors["thermal_power"].native_value is None
    assert sensors["monthly_cop"].native_value == 3.45
    assert sensors["flow_temperature"].available
    assert sensors["flow_temperature"].native_value == 35


async def test_configure_and_change_model(
    hass: HomeAssistant, enable_custom_integrations: None
) -> None:
    """Auto follows a model change while the config entry keeps its identity."""
    flow = hass.config_entries.flow
    host = "heatpump.example"
    with (
        patch(
            "custom_components.weishaupt_modbus.config_flow.check_modbus_connection",
            new=AsyncMock(),
        ),
        patch(
            "custom_components.weishaupt_modbus.async_setup_entry", return_value=True
        ),
    ):
        form = await flow.async_init(CONST.DOMAIN, context={"source": SOURCE_USER})
        result = await flow.async_configure(
            form["flow_id"],
            {
                CONF.HOST: host,
                CONF.MAC: "02:00:00:00:00:01",
                CONF.MODEL: WSB_8,
                CONF.FIRMWARE: " V5.2 Rev. 14 ",
            },
        )
        assert result["type"] is FlowResultType.CREATE_ENTRY
        entry = result["result"]
        identity = entry.unique_id
        assert entry.data[CONF.FIRMWARE] == CPU_52_R14
        assert pump_layout(entry.data) is PumpLayout.WSB_43103
        assert entry.data[CONF.KENNFELD_FILE] == AUTO
        assert kennfeld_file(entry.data) == "weishaupt_wsb8_armea_kennfeld.json"
        form = await flow.async_init(
            CONST.DOMAIN,
            context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
        )
        result = await flow.async_configure(
            form["flow_id"],
            {CONF.HOST: host, CONF.MODEL: "WBB 20", CONF.FIRMWARE: "V5.3"},
        )
        assert result["reason"] == "reconfigure_successful"
        assert entry.unique_id == identity
        assert pump_layout(entry.data) is PumpLayout.STANDARD
        assert entry.data[CONF.FIRMWARE] == "V5.3"
        assert kennfeld_file(entry.data) == "weishaupt_wbb20_kennfeld.json"


async def test_reconfigure_legacy_map(
    hass: HomeAssistant, enable_custom_integrations: None
) -> None:
    """Adding a profile must preserve an existing custom map and entry ID."""
    flow = hass.config_entries.flow
    host = "heatpump.example"
    with (
        patch(
            "custom_components.weishaupt_modbus.config_flow.check_modbus_connection",
            new=AsyncMock(),
        ),
        patch(
            "custom_components.weishaupt_modbus.async_setup_entry", return_value=True
        ),
    ):
        form = await flow.async_init(CONST.DOMAIN, context={"source": SOURCE_USER})
        result = await flow.async_configure(
            form["flow_id"], {CONF.HOST: host, CONF.MAC: "02:00:00:00:00:02"}
        )
        entry = result["result"]
        entry_id = entry.entry_id
        data = dict(entry.data)
        del data[CONF.MODEL], data[CONF.FIRMWARE]
        data[CONF.KENNFELD_FILE] = "original_kennfeld.json"
        hass.config_entries.async_update_entry(entry, data=data)
        assert pump_layout(data) is PumpLayout.STANDARD
        form = await flow.async_init(
            CONST.DOMAIN, context={"source": SOURCE_RECONFIGURE, "entry_id": entry_id}
        )
        result = await flow.async_configure(
            form["flow_id"],
            {CONF.HOST: host, CONF.MODEL: WSB_8, CONF.FIRMWARE: "V5.2 R14"},
        )
        assert result["reason"] == "reconfigure_successful"
        assert entry.entry_id == entry_id
        assert kennfeld_file(entry.data) == "original_kennfeld.json"


@pytest.mark.parametrize(
    "contents", [None, "{", "[]", '{"compiled_grid":{"0":["oops",5]}}']
)
async def test_manual_file_failure(
    hass: HomeAssistant,
    isolated_config_dir: Path,
    contents: str | None,
) -> None:
    """Never substitute an automatic map for a missing or invalid manual choice."""
    folder = isolated_config_dir / "custom_components" / CONST.DOMAIN / "kennfeld"
    await hass.async_add_executor_job(folder.mkdir, 0o755, True, True)
    manual = "custom_kennfeld.json"
    if contents is not None:
        await hass.async_add_executor_job(
            (folder / manual).write_text, contents, "utf-8"
        )
    data = {CONF.MODEL: WSB_8, CONF.KENNFELD_FILE: manual}
    power = PowerMap(MagicMock(data=data), hass)
    await power.initialize()
    assert power.map(0, 350) is None


class Controller(MockModbusUnit):
    """Record every request during setup and subsequent polls."""

    def __init__(self) -> None:
        """Create a controller with an empty request log."""
        super().__init__(MockModbusConnection(), 1)
        self.holding_reads: list[tuple[int, int]] = []

    async def read_input_registers(self, address: int, count: int) -> list[int]:
        """Return raw temperatures and demand for the reference sample."""
        values = {30002: 70, 33103: 16, 33104: 370}
        return [values.get(i, 0) for i in range(address, address + count)]

    async def read_holding_registers(self, address: int, count: int) -> list[int]:
        """Use distinct values to catch a swapped pump setting."""
        self.holding_reads.append((address, count))
        values = {43103: 54, 43104: 70, 43105: 56}
        return [values.get(i, 0) for i in range(address, address + count)]


@pytest.mark.parametrize(
    ("model", "firmware", "verified"),
    [
        (WSB_8, "V5.2 R14", True),
        (WSB_8, "V5.2 R15", False),
        (WSB_8, UNKNOWN, False),
        ("WSB 6-A-RME-AI", "V5.2 R14", False),
    ],
)
async def test_pump_profile(model: str, firmware: str, verified: bool) -> None:
    """Exercise actual probes, read plans, decoded values and entity availability."""
    entry = MagicMock(
        data={CONF.MODEL: model, CONF.FIRMWARE: firmware, CONF.MAC: "example"}
    )
    unit = Controller()
    device = Weishaupt(unit, ["heat_pump"], pump_layout=pump_layout(entry.data))
    report = await device.async_update()
    assert not report.failed
    assert device.heat_pump_input.flow_temperature == 37
    assert device.heat_pump_config is None
    descriptions = [d for d in get_entities(entry) if d.report_name == "heat_pump"]
    assert all(isinstance(d, SensorDescription) for d in descriptions)
    sensor_descriptions = [d for d in descriptions if isinstance(d, SensorDescription)]
    pumps = [d for d in sensor_descriptions if d.update_report == "wsb_pump_settings"]
    if not verified:
        assert unit.holding_reads == []
        assert not pumps
        return
    assert {r for start, n in unit.holding_reads for r in range(start, start + n)} == {
        43103,
        43104,
        43105,
    }
    assert device.wsb_pump_settings is not None
    with pytest.raises(AttributeError):
        await device.wsb_pump_settings.write("heating_pump_power_setpoint", 50)
    coordinator = MagicMock(last_update_success=True, data=report, device=device)
    sensors = [WeishauptSensor(coordinator, d, entry) for d in pumps]
    assert all(sensor.available for sensor in sensors)
    assert {s.description.key: s.native_value for s in sensors} == {
        "heating_pump_power_setpoint": 54,
        "cooling_pump_power_setpoint": 70,
        "hot_water_pump_power_setpoint": 56,
    }
    coordinator.data = SimpleNamespace(updated={"heat_pump_input"})
    assert all(not sensor.available for sensor in sensors)


async def test_standard_registers_unchanged() -> None:
    """An example threshold in the discussion does not remap WBB registers."""
    for data in ({}, {CONF.MODEL: "WBB 12", CONF.FIRMWARE: "V5.3"}):
        unit = Controller()
        device = Weishaupt(unit, ["heat_pump"], pump_layout=pump_layout(data))
        await device.async_update()
        assert device.heat_pump_config is not None
        assert device.heat_pump_config.heating_pump_power_setpoint == 70
        assert device.heat_pump_config.cooling_pump_power_setpoint == 56
        assert device.wsb_pump_settings is None


def test_heat_pump_config_helper() -> None:
    """Return heat_pump_config on STANDARD layout and raise when unavailable."""
    standard_device = Weishaupt(
        Controller(), ["heat_pump"], pump_layout=PumpLayout.STANDARD
    )
    assert _heat_pump_config(standard_device) is standard_device.heat_pump_config

    wsb_device = Weishaupt(
        Controller(), ["heat_pump"], pump_layout=PumpLayout.WSB_UNVERIFIED
    )
    with pytest.raises(RuntimeError, match="unavailable"):
        _heat_pump_config(wsb_device)


@pytest.mark.usefixtures("isolated_config_dir")
async def test_estimate_from_raw_registers(hass: HomeAssistant) -> None:
    """Pass tenths through the actual decoder and back into the selected grid."""
    data = {CONF.MAC: "example", CONF.MODEL: WSB_8, CONF.KENNFELD_FILE: AUTO}
    entry = MagicMock(data=data)
    power = PowerMap(entry, hass)
    await power.initialize()
    entry.runtime_data = SimpleNamespace(powermap=power)
    device = Weishaupt(
        Controller(), ["system", "heat_pump"], pump_layout=pump_layout(data)
    )
    report = await device.async_update()
    coordinator = MagicMock(device=device, data=report, last_update_success=True)
    desc = next(
        e
        for e in get_entities(entry)
        if isinstance(e, SensorDescription) and e.key == "thermal_power"
    )
    sensor = WeishauptSensor(coordinator, desc, entry)
    assert device.system_input.intake_temperature == 7
    assert device.heat_pump_input.flow_temperature == 37
    assert sensor.available
    assert sensor.native_value == pytest.approx(1257.5568)
    coordinator.data = SimpleNamespace(updated={"heat_pump_input"})
    assert not sensor.available


def test_cleanup_heat_pump_layout_entities() -> None:
    """Switching layouts removes only entities owned by other layouts."""
    entry = MagicMock(
        entry_id="entry-1",
        data={CONF.MAC: "aa:bb:cc:dd:ee:ff"},
    )
    old_number = SimpleNamespace(
        entity_id="number.heating_pump_power_setpoint",
        domain="number",
        unique_id="aa:bb:cc:dd:ee:ff_heat_pump_heating_pump_power_setpoint",
    )
    wsb_sensor = SimpleNamespace(
        entity_id="sensor.heating_pump_power_setpoint",
        domain="sensor",
        unique_id="aa:bb:cc:dd:ee:ff_heat_pump_heating_pump_power_setpoint",
    )
    common_sensor = SimpleNamespace(
        entity_id="sensor.flow_temperature",
        domain="sensor",
        unique_id="aa:bb:cc:dd:ee:ff_heat_pump_flow_temperature",
    )
    registry = MagicMock()
    registry.entities.get_entries_for_config_entry_id.return_value = [
        old_number,
        wsb_sensor,
        common_sensor,
    ]

    with patch(
        "custom_components.weishaupt_modbus.migrate_helpers.er.async_get",
        return_value=registry,
    ):
        cleanup_heat_pump_layout_entities(entry, MagicMock(), PumpLayout.WSB_43103)

    registry.async_remove.assert_called_once_with(old_number.entity_id)


def test_cleanup_heat_pump_layout_entities_without_mac() -> None:
    """Skip cleanup safely if the entry has no MAC address."""
    entry = MagicMock(entry_id="entry-1", data={})
    with patch(
        "custom_components.weishaupt_modbus.migrate_helpers.er.async_get",
    ) as get_registry:
        cleanup_heat_pump_layout_entities(entry, MagicMock(), PumpLayout.STANDARD)
    get_registry.assert_not_called()


async def test_reconfigure_preserves_custom_model_and_firmware(
    hass: HomeAssistant, enable_custom_integrations: None
) -> None:
    """Reconfigure keeps unlisted saved model and custom firmware options."""
    flow = hass.config_entries.flow
    host = "heatpump.example"
    with (
        patch(
            "custom_components.weishaupt_modbus.config_flow.check_modbus_connection",
            new=AsyncMock(),
        ),
        patch(
            "custom_components.weishaupt_modbus.async_setup_entry",
            return_value=True,
        ),
    ):
        form = await flow.async_init(CONST.DOMAIN, context={"source": SOURCE_USER})
        result = await flow.async_configure(
            form["flow_id"],
            {CONF.HOST: host, CONF.MAC: "02:00:00:00:00:03"},
        )
        entry = result["result"]
        hass.config_entries.async_update_entry(
            entry,
            data={
                **entry.data,
                CONF.MODEL: "WSB 99-Custom",
                CONF.FIRMWARE: "V5.9",
            },
        )
        form = await flow.async_init(
            CONST.DOMAIN,
            context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
        )
        assert form["type"] is FlowResultType.FORM
        result = await flow.async_configure(
            form["flow_id"],
            {CONF.HOST: host},
        )
        assert result["reason"] == "reconfigure_successful"
        assert entry.data[CONF.MODEL] == "WSB 99-Custom"
        assert entry.data[CONF.FIRMWARE] == "V5.9"
