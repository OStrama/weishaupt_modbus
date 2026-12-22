"""Tests for Weishaupt WebIF coordinator and entities."""

import asyncio
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from weishaupt_webif_api import WebifConnection, WeishauptWebifError

from custom_components.weishaupt_modbus.const import CONF, CONST
from custom_components.weishaupt_modbus.webif.coordinator import (
    WeishauptWebifCoordinator,
)
from custom_components.weishaupt_modbus.webif.description.all import get_webif_entities
from custom_components.weishaupt_modbus.webif.description.description import (
    WebifSensorDescription,
)
from custom_components.weishaupt_modbus.webif.description.heating_circuits import (
    WEBIF_HEATING_CIRCUIT,
    WEBIF_HEATING_CIRCUIT2,
    WEBIF_HEATING_CIRCUIT3,
    WEBIF_HEATING_CIRCUIT4,
    WEBIF_HEATING_CIRCUIT5,
)
from custom_components.weishaupt_modbus.webif.description.params import (
    PARAMS_TEMPERATURE,
    SensorParams,
)
from custom_components.weishaupt_modbus.webif.description.secondary_heat_source import (
    WEBIF_SECONDARY_HEAT_SOURCE,
)
from custom_components.weishaupt_modbus.webif.description.statistics import (
    WEBIF_STATISTICS,
)
from custom_components.weishaupt_modbus.webif.description.waermepumpe import (
    WEBIF_HEAT_PUMP,
)
from custom_components.weishaupt_modbus.webif.entity import WebifSensor
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import UpdateFailed


def _make_webif_sensor(
    *,
    report_name: str,
    data: dict[tuple[str, str], float | str] | None = None,
    key: str = "flow_temperature",
    params: SensorParams = PARAMS_TEMPERATURE,
) -> WebifSensor:
    """Create a WebifSensor with a mocked coordinator."""
    coordinator = MagicMock()
    coordinator.last_update_success = True
    coordinator.data = data if data is not None else {}

    entry = MagicMock()
    entry.data = {
        CONF.MAC: "AA:BB:CC:DD:EE:FF",
        CONF.MODEL: "WBB 12",
        CONF.FIRMWARE: "V5.2",
    }

    description = WebifSensorDescription(
        key=key,
        report_name=report_name,
        params=params,
    )
    return WebifSensor(coordinator, description, entry)


def _sensor(
    coordinator: WeishauptWebifCoordinator,
    category: str,
    key: str = "flow_temperature",
) -> WebifSensor:
    """Create a WebifSensor bound to a real coordinator."""
    return WebifSensor(
        coordinator,
        WebifSensorDescription(
            key=key,
            report_name=category,
            params=PARAMS_TEMPERATURE,
        ),
        coordinator.entry,
    )


def test_webif_sensor_availability_tracks_validated_field_data() -> None:
    """Entities become available only when their own category and field are present."""
    unpolled = _make_webif_sensor(
        report_name="heat_pump",
        data={("heating_circuit", "flow_temperature"): 32.5},
    )
    assert unpolled.available is False
    assert unpolled.native_value is None

    polled = _make_webif_sensor(
        report_name="heat_pump",
        data={("heat_pump", "flow_temperature"): 37.5},
    )
    assert polled.available is True
    assert polled.native_value == 37.5


@pytest.mark.parametrize(
    ("raw", "params", "expected"),
    [
        (None, PARAMS_TEMPERATURE, None),
        ("", PARAMS_TEMPERATURE, None),
        ("--", PARAMS_TEMPERATURE, None),
        ("0", PARAMS_TEMPERATURE, 0.0),
        ("37,5", PARAMS_TEMPERATURE, 37.5),
        ("nan", PARAMS_TEMPERATURE, None),
        ("inf", PARAMS_TEMPERATURE, None),
        ("not-a-number", PARAMS_TEMPERATURE, None),
        ("heating", SensorParams(is_enum=True), "heating"),
        ("V5.3", SensorParams(), "V5.3"),
    ],
)
def test_webif_sensor_description_value_validation(
    raw: str | None,
    params: SensorParams,
    expected: float | str | None,
) -> None:
    """Validate numeric parsing, non-finite rejection, and string/enum passthrough."""
    desc = WebifSensorDescription(
        key="field",
        report_name="heat_pump",
        params=params,
    )
    assert desc.value({"field": raw}) == expected


@pytest.mark.asyncio
async def test_webif_coordinator_tracks_updated_categories(
    hass: HomeAssistant,
) -> None:
    """Track category availability across round-robin polls and invalid payloads."""
    api = MagicMock()
    api.request_delay = 0.0
    api.cooldown_remaining = 0.0
    api.update_all = AsyncMock(
        side_effect=[
            {"heating_circuit": {"flow_temperature": "32.5"}},
            {"heat_pump": None},
        ]
    )

    entry = MagicMock()
    entry.data = {
        CONF.CB_WEBIF_HK1: True,
        CONF.CB_WEBIF_WP: True,
    }

    coordinator = WeishauptWebifCoordinator(
        hass=hass,
        api=api,
        entry=entry,
        mcu_lock=asyncio.Lock(),
    )

    await coordinator._async_update_data()
    assert coordinator.updated_categories == {"heating_circuit"}
    assert coordinator.data["heating_circuit", "flow_temperature"] == 32.5

    coordinator.updated_categories.add("heat_pump")
    await coordinator._async_update_data()
    assert coordinator.updated_categories == {"heating_circuit"}


@pytest.mark.asyncio
async def test_webif_coordinator_isolates_categories_and_notifies_consecutive_failures(
    hass: HomeAssistant,
) -> None:
    """Failure in one category leaves others available; consecutive failures notify."""
    api = MagicMock(request_delay=0.0, cooldown_remaining=0.0)
    api.update_all = AsyncMock(
        side_effect=[
            {"heating_circuit": {"flow_temperature": "0"}},
            {"heat_pump": {"flow_temperature": "37,5", "return_temperature": "32"}},
            TimeoutError(),
            WeishauptWebifError("offline"),
            {"heating_circuit": {"flow_temperature": "0"}},
            {"heat_pump": {"flow_temperature": "nan", "return_temperature": "33"}},
        ]
    )
    entry = MagicMock(
        data={CONF.MAC: "example", CONF.CB_WEBIF_HK1: True, CONF.CB_WEBIF_WP: True}
    )
    lock = asyncio.Lock()
    coord = WeishauptWebifCoordinator(hass, api, entry, lock)
    circuit = _sensor(coord, "heating_circuit")
    flow = _sensor(coord, "heat_pump")
    water = _sensor(coord, "heat_pump", "return_temperature")
    assert (circuit.available, flow.available) == (False, False)

    observed: list[tuple[bool, bool]] = []
    remove = coord.async_add_listener(
        lambda: observed.append((circuit.available, flow.available))
    )

    await coord.async_refresh()
    await coord.async_refresh()
    assert (circuit.native_value, flow.native_value) == (0.0, 37.5)

    # First failure affects heating_circuit only; heat_pump stays available.
    await coord.async_refresh()
    assert observed[-1] == (False, True)
    assert (circuit.available, flow.available) == (False, True)

    # Consecutive failure affects heat_pump and notifies listeners cleanly.
    await coord.async_refresh()
    assert not lock.locked()
    assert observed[-1] == (False, False)
    assert (circuit.available, flow.available) == (False, False)

    # Recovery and partial page with invalid float ("nan").
    await coord.async_refresh()
    await coord.async_refresh()
    assert (circuit.available, water.available, flow.available) == (True, True, False)
    assert circuit.native_value == 0.0
    assert water.native_value == 33.0
    assert api.update_all.await_count == 6
    remove()


@pytest.mark.asyncio
async def test_cooldown_leaves_controller_free_for_modbus(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A known cooldown must not reserve the controller or skip a category."""
    lock = asyncio.Lock()
    api = MagicMock(request_delay=0.0, cooldown_remaining=8.0)
    entry = MagicMock(data={CONF.CB_WEBIF_HK1: True, CONF.CB_WEBIF_WP: True})
    coord = WeishauptWebifCoordinator(hass, api, entry, lock)
    order: list[str] = []

    async def pause(seconds: float) -> None:
        assert seconds == 8.0
        assert not lock.locked()
        async with lock:
            order.append("modbus")
        api.cooldown_remaining = 0.0

    async def fetch(categories: list[str]) -> dict[str, dict[str, str]]:
        assert lock.locked()
        order.extend(categories)
        return {categories[0]: {"flow_temperature": "37"}}

    api.update_all = fetch
    with monkeypatch.context() as patch:
        patch.setattr(asyncio, "sleep", pause)
        await coord._async_update_data()
        await coord._async_update_data()

    assert order == ["modbus", "heating_circuit", "heat_pump"]
    assert not lock.locked()


@pytest.mark.asyncio
async def test_cancelled_cooldown_preserves_next_category(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A cancelled wait sends nothing and keeps the pending category."""
    api = MagicMock(request_delay=0.0, cooldown_remaining=5.0)
    api.update_all = AsyncMock(return_value={})
    entry = MagicMock(data={CONF.CB_WEBIF_HK1: True, CONF.CB_WEBIF_WP: True})
    lock = asyncio.Lock()
    coord = WeishauptWebifCoordinator(hass, api, entry, lock)

    with monkeypatch.context() as patch:
        patch.setattr(asyncio, "sleep", AsyncMock(side_effect=asyncio.CancelledError))
        with pytest.raises(asyncio.CancelledError):
            await coord._async_update_data()

    assert not lock.locked()
    api.update_all.assert_not_awaited()
    api.cooldown_remaining = 0.0
    await coord._async_update_data()
    api.update_all.assert_awaited_once_with(["heating_circuit"])


@pytest.mark.asyncio
async def test_webif_coordinator_with_real_client_partial_and_incomplete_pages(
    hass: HomeAssistant,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Exercise real WebifConnection against normal, incomplete, and partial pages."""

    def page(value: str, extra: str = "") -> str:
        return (
            '<div class="col-3"></div>' * 2
            + '<div class="col-3"><div class="nav-link browseobj">'
            + f"<h5>Vorlauftemperatur</h5>{value}</div>{extra}</div>"
        )

    extra = '<div class="nav-link browseobj"><h5>Rücklauftemperatur</h5>30</div>'
    pages = iter(
        [
            page("37", extra),
            "<html>header</html>",
            page("38"),
            page("--"),
            page("38", extra),
        ]
    )
    sent: list[str] = []
    lock = asyncio.Lock()

    def serve(request: httpx.Request) -> httpx.Response:
        assert lock.locked()
        sent.append(request.method)
        return httpx.Response(200, text=next(pages))

    real_async_client = httpx.AsyncClient

    def make_client(**kwargs: Any) -> httpx.AsyncClient:
        kwargs["transport"] = httpx.MockTransport(serve)
        return real_async_client(**kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", make_client)

    api = WebifConnection(
        "example.invalid",
        "fixture",
        "fixture",
        request_delay=0.0,
        cooldown_delay=0.0,
        storage_path=tmp_path,
        normalized=True,
    )
    api._initialized = True
    api._token = "F9AF"
    api._stack_codes = {"Waermepumpe": "01"}
    entry = MagicMock(data={CONF.MAC: "example", CONF.CB_WEBIF_WP: True})
    coord = WeishauptWebifCoordinator(hass, api, entry, lock)
    flow = _sensor(coord, "heat_pump")
    water = _sensor(coord, "heat_pump", "return_temperature")

    await coord.async_refresh()
    assert flow.native_value == 37.0
    assert water.native_value == 30.0

    # Incomplete HTTP 200 clears the failed category cleanly.
    await coord.async_refresh()
    assert not flow.available
    assert not water.available

    # Partial page restores only present field.
    await coord.async_refresh()
    assert flow.native_value == 38.0
    assert not water.available

    # "--" normalizes to None -> unavailable.
    await coord.async_refresh()
    assert not flow.available

    # Full page restores both fields.
    await coord.async_refresh()
    assert flow.native_value == 38.0
    assert water.native_value == 30.0
    assert sent == ["GET"] * 5

    await api.close()


@pytest.mark.asyncio
async def test_webif_coordinator_raises_update_failed_on_error(
    hass: HomeAssistant,
) -> None:
    """Convert WebIF client errors into UpdateFailed."""
    api = MagicMock()
    api.request_delay = 0.0
    api.cooldown_remaining = 0.0
    api.update_all = AsyncMock(side_effect=WeishauptWebifError("connection failed"))

    entry = MagicMock()
    entry.data = {CONF.CB_WEBIF_WP: True}

    coordinator = WeishauptWebifCoordinator(
        hass=hass,
        api=api,
        entry=entry,
        mcu_lock=asyncio.Lock(),
    )

    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()


@pytest.mark.asyncio
async def test_webif_coordinator_no_categories_mock_and_timeout(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Handle empty category selection, mock mode, and timeouts."""
    api = MagicMock()
    api.request_delay = 0.0
    api.cooldown_remaining = 0.0
    api.update_all = AsyncMock(side_effect=TimeoutError("timed out"))
    api.update_all_mock = AsyncMock(
        return_value={"heat_pump": {"flow_temperature": "31.0"}}
    )

    empty_entry = MagicMock()
    empty_entry.data = {}
    empty_coordinator = WeishauptWebifCoordinator(
        hass=hass,
        api=api,
        entry=empty_entry,
        mcu_lock=asyncio.Lock(),
    )
    assert await empty_coordinator._async_update_data() == {}
    api.update_all.assert_not_awaited()

    mock_entry = MagicMock()
    mock_entry.data = {
        CONF.CB_WEBIF_WP: True,
        CONF.CB_WEBIF_MOCKUP_DATA: True,
    }
    mock_coordinator = WeishauptWebifCoordinator(
        hass=hass,
        api=api,
        entry=mock_entry,
        mcu_lock=asyncio.Lock(),
    )
    api.cooldown_remaining = 5.0
    with monkeypatch.context() as patch:
        sleep = AsyncMock()
        patch.setattr(asyncio, "sleep", sleep)
        result = await mock_coordinator._async_update_data()
        sleep.assert_not_awaited()
    api.cooldown_remaining = 0.0
    assert result["heat_pump", "flow_temperature"] == 31.0
    api.update_all_mock.assert_awaited_once_with(["heat_pump"])

    timeout_entry = MagicMock()
    timeout_entry.data = {CONF.CB_WEBIF_WP: True}
    timeout_coordinator = WeishauptWebifCoordinator(
        hass=hass,
        api=api,
        entry=timeout_entry,
        mcu_lock=asyncio.Lock(),
    )
    with pytest.raises(UpdateFailed):
        await timeout_coordinator._async_update_data()


def test_webif_categories_and_entities_for_all_options(hass: HomeAssistant) -> None:
    """Selecting every WebIF checkbox enables all categories and entity descriptions."""
    empty_entry = MagicMock()
    empty_entry.data = {}
    assert get_webif_entities(empty_entry) == []

    all_entry = MagicMock()
    all_entry.data = {
        CONF.CB_WEBIF_HK1: True,
        CONF.CB_WEBIF_HK2: True,
        CONF.CB_WEBIF_HK3: True,
        CONF.CB_WEBIF_HK4: True,
        CONF.CB_WEBIF_HK5: True,
        CONF.CB_WEBIF_WP: True,
        CONF.CB_WEBIF_2WEZ: True,
        CONF.CB_WEBIF_SATISTICS: True,
    }

    coordinator = WeishauptWebifCoordinator(
        hass=hass,
        api=MagicMock(),
        entry=all_entry,
        mcu_lock=asyncio.Lock(),
    )
    assert coordinator._get_categories() == [
        "heating_circuit",
        "heating_circuit2",
        "heating_circuit3",
        "heating_circuit4",
        "heating_circuit5",
        "heat_pump",
        "electric_heater",
        "statistics",
    ]
    assert get_webif_entities(all_entry) == [
        *WEBIF_HEATING_CIRCUIT,
        *WEBIF_HEATING_CIRCUIT2,
        *WEBIF_HEATING_CIRCUIT3,
        *WEBIF_HEATING_CIRCUIT4,
        *WEBIF_HEATING_CIRCUIT5,
        *WEBIF_HEAT_PUMP,
        *WEBIF_SECONDARY_HEAT_SOURCE,
        *WEBIF_STATISTICS,
    ]


def test_webif_sensor_native_value_and_device_info() -> None:
    """Format scalar, enum, and missing values and expose WebIF DeviceInfo."""
    enum_sensor = _make_webif_sensor(
        report_name="heat_pump",
        key="mode",
        params=SensorParams(is_enum=True),
        data={("heat_pump", "mode"): "heating"},
    )
    assert enum_sensor.native_value == "heat_pump_mode_heating"

    info = enum_sensor.device_info
    assert info["identifiers"] == {(CONST.DOMAIN, "AA:BB:CC:DD:EE:FF_webif_heat_pump")}
    assert info["translation_key"] == "dev_webif_heat_pump"
    assert info["manufacturer"] == "Weishaupt"
    assert info["model"] == "WBB 12"
    assert info["sw_version"] == "V5.2"
