"""Tests for Weishaupt WebIF coordinator and entities."""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

from httpx import AsyncClient, MockTransport, Request, Response
import pytest
from weishaupt_webif_api import WeishauptWebifError

from custom_components.weishaupt_modbus.const import CONF
from custom_components.weishaupt_modbus.webif.connection import PollingWebifConnection
from custom_components.weishaupt_modbus.webif.coordinator import (
    Reading,
    WeishauptWebifCoordinator,
)
from custom_components.weishaupt_modbus.webif.description.description import (
    WebifSensorDescription,
)
from custom_components.weishaupt_modbus.webif.description.params import (
    PARAMS_TEMPERATURE,
)
from custom_components.weishaupt_modbus.webif.entity import WebifSensor
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import UpdateFailed


def _make_webif_sensor(
    *,
    report_name: str,
    updated_categories: set[str],
    last_update_success: bool = True,
) -> WebifSensor:
    """Create a WebifSensor with a mocked coordinator."""
    coordinator = MagicMock()
    coordinator.last_update_success = last_update_success
    coordinator.updated_categories = updated_categories
    coordinator.data = {}
    if last_update_success and report_name in updated_categories:
        coordinator.data[report_name, "flow_temperature"] = Reading(32.5, "earlier")

    entry = MagicMock()
    entry.data = {CONF.MAC: "AA:BB:CC:DD:EE:FF"}

    description = WebifSensorDescription(
        key="flow_temperature",
        report_name=report_name,
        params=PARAMS_TEMPERATURE,
    )
    return WebifSensor(coordinator, description, entry)


def test_webif_sensor_availability_tracks_category_and_coordinator() -> None:
    """Mark WebIF sensors unavailable until their category has been polled."""
    unpolled = _make_webif_sensor(
        report_name="heat_pump",
        updated_categories={"heating_circuit"},
    )
    assert unpolled.available is False

    polled = _make_webif_sensor(
        report_name="heat_pump",
        updated_categories={"heating_circuit", "heat_pump"},
    )
    assert polled.available is True

    failed = _make_webif_sensor(
        report_name="heat_pump",
        updated_categories={"heating_circuit", "heat_pump"},
        last_update_success=False,
    )
    assert failed.available is False


@pytest.mark.asyncio
async def test_webif_coordinator_tracks_updated_categories(
    hass: HomeAssistant,
) -> None:
    """Track category availability across round-robin polls and invalid payloads."""
    api = MagicMock()
    api.request_delay = 0.0
    api.update_all = AsyncMock(
        side_effect=[
            {"heating_circuit": {"flow_temperature": 32.5}},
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

    coordinator.updated_categories.add("heat_pump")
    await coordinator._async_update_data()
    assert coordinator.updated_categories == {"heating_circuit"}


@pytest.mark.asyncio
async def test_webif_coordinator_raises_update_failed_on_error(
    hass: HomeAssistant,
) -> None:
    """Convert WebIF client errors into UpdateFailed."""
    api = MagicMock()
    api.request_delay = 0.0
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


def _sensor(
    coordinator: WeishauptWebifCoordinator, category: str, key: str = "flow_temperature"
) -> WebifSensor:
    return WebifSensor(
        coordinator,
        WebifSensorDescription(
            key=key, report_name=category, params=PARAMS_TEMPERATURE
        ),
        coordinator.entry,
    )


async def test_round_robin_keeps_independent_readings(hass: HomeAssistant) -> None:
    """Repeated failures notify both sets of listeners, even with the same key."""
    api = MagicMock(request_delay=0)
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
    assert not circuit.available and not flow.available
    observed = []
    remove = coord.async_add_listener(
        lambda: observed.append(
            (circuit.extra_state_attributes, flow.extra_state_attributes)
        )
    )
    for _ in range(2):
        await coord.async_refresh()
    assert (circuit.native_value, flow.native_value) == (0, 37.5)
    confirmed = coord.data["heat_pump", "flow_temperature"].verified_at
    await coord.async_refresh()
    assert observed[-1][0]["wem_stale"] and not observed[-1][1]["wem_stale"]
    await coord.async_refresh()
    assert not lock.locked()
    assert observed[-1][0]["wem_stale"] and observed[-1][1]["wem_stale"]
    assert circuit.available and flow.available
    await coord.async_refresh()
    await coord.async_refresh()
    assert circuit.extra_state_attributes == {"wem_stale": False}
    assert water.native_value == 33
    assert flow.native_value == 37.5
    assert flow.extra_state_attributes == {
        "wem_stale": True,
        "wem_last_verified": confirmed,
    }
    assert api.update_all.await_count == 6
    remove()


async def test_real_webif_cache_and_partial_pages(
    hass: HomeAssistant, tmp_path: Path
) -> None:
    """The pinned client returns a cached category after an incomplete HTTP 200."""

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
    sent = []
    lock = asyncio.Lock()

    def serve(request: Request) -> Response:
        assert lock.locked()
        sent.append(request.method)
        return Response(200, text=next(pages))

    api = PollingWebifConnection(
        "example.invalid", "fixture", "fixture", request_delay=0, storage_path=tmp_path
    )
    api._initialized = True
    api._token = "fixture"
    api._stack_codes = {"Waermepumpe": "01"}
    entry = MagicMock(data={CONF.MAC: "example", CONF.CB_WEBIF_WP: True})
    coord = WeishauptWebifCoordinator(hass, api, entry, lock)
    flow = _sensor(coord, "heat_pump")
    water = _sensor(coord, "heat_pump", "return_temperature")

    async with AsyncClient(
        base_url="http://example.invalid", transport=MockTransport(serve)
    ) as http:
        api._client = http
        await coord.async_refresh()
        assert flow.native_value == 37 and water.native_value == 30
        first = coord.data["heat_pump", "flow_temperature"]
        await coord.async_refresh()
        assert api.get_value("heat_pump", "flow_temperature") == "37"
        assert flow.extra_state_attributes == {
            "wem_stale": True,
            "wem_last_verified": first.verified_at,
        }
        await coord.async_refresh()
        assert flow.native_value == 38 and flow.extra_state_attributes == {
            "wem_stale": False
        }
        assert water.native_value == 30 and water.extra_state_attributes["wem_stale"]
        await coord.async_refresh()
        assert flow.native_value == 38 and flow.extra_state_attributes["wem_stale"]
        await coord.async_refresh()
        assert (
            flow.extra_state_attributes
            == water.extra_state_attributes
            == {"wem_stale": False}
        )
        assert api.stats["successes"] == 4
        assert sent == ["GET"] * 5
        assert api.requests_sent == 1


async def test_budget_includes_redirects_and_resets(tmp_path: Path) -> None:
    """Stop before send eight and apply a new budget on the next client."""
    sent = []

    def redirect(request: Request) -> Response:
        sent.append(request.method)
        return Response(302, headers={"Location": "/again"})

    api = PollingWebifConnection(
        "example.invalid", "fixture", "fixture", request_delay=0, storage_path=tmp_path
    )
    api._initialized = True
    api._token = "fixture"
    api._stack_codes = {"Waermepumpe": "01"}
    for poll in (1, 2):
        async with AsyncClient(
            base_url="http://example.invalid",
            transport=MockTransport(redirect),
            follow_redirects=True,
        ) as http:
            api._client = http
            with pytest.raises(WeishauptWebifError, match="request limit"):
                await api.update_all(["heat_pump"])
        assert len(sent) == 7 * poll
        assert api.requests_sent == 7


async def test_mock_data_does_not_require_http(
    hass: HomeAssistant, tmp_path: Path
) -> None:
    """Development fixtures still use the library's static mock data."""
    api = PollingWebifConnection(
        "example.invalid", "fixture", "fixture", request_delay=0, storage_path=tmp_path
    )
    entry = MagicMock(
        data={
            CONF.MAC: "example",
            CONF.CB_WEBIF_WP: True,
            CONF.CB_WEBIF_MOCKUP_DATA: True,
        }
    )
    coord = WeishauptWebifCoordinator(hass, api, entry, asyncio.Lock())
    await coord.async_refresh()
    assert _sensor(coord, "heat_pump").native_value == 63
    assert api.requests_sent == 0


async def test_login_replay_uses_same_budget(tmp_path: Path) -> None:
    """The same wire counter covers authentication and successful replay."""
    sent = []

    def serve(request: Request) -> Response:
        sent.append(request.method)
        if len(sent) == 1:
            return Response(200, text='<input name="pass">')
        if request.method == "POST":
            return Response(303, headers={"Location": "/home.html"})
        if request.url.path == "/home.html":
            return Response(200, text="Home")
        return Response(
            200,
            text=(
                '<div class="col-3"></div>' * 2
                + '<div class="col-3"><div class="nav-link browseobj">'
                + "<h5>Vorlauftemperatur</h5>35</div></div>"
            ),
        )

    api = PollingWebifConnection(
        "example.invalid", "fixture", "fixture", request_delay=0, storage_path=tmp_path
    )
    api._initialized = True
    api._token = "fixture"
    api._stack_codes = {"Waermepumpe": "01"}
    async with AsyncClient(
        base_url="http://example.invalid",
        transport=MockTransport(serve),
        follow_redirects=True,
    ) as http:
        api._client = http
        result = await api.update_all(["heat_pump"])
        assert result["heat_pump"]["flow_temperature"] == "35"
        assert sent == ["GET", "POST", "GET", "GET"]
        assert api.requests_sent == 4
