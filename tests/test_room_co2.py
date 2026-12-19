"""Runtime tests for Home Assistant's sensor selector and outbound readings."""

from datetime import timedelta
from importlib.util import find_spec
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

if find_spec("homeassistant"):
    from aiohttp import ClientSession, web
    from aiohttp.test_utils import TestServer
    from homeassistant.core import State
    from homeassistant.util import dt as dt_util
    from custom_components.aquaticlog import room_co2
    from custom_components.aquaticlog.api import AquaticLogApi, AquaticLogConnectionError
    from custom_components.aquaticlog.config_flow import RoomCo2OptionsFlow
    from custom_components.aquaticlog.models import parse_feed

ENTITY = "sensor.living_room_co2"
ATTRS = {"device_class": "carbon_dioxide", "unit_of_measurement": "ppm"}


@unittest.skipUnless(find_spec("homeassistant"), "Install Home Assistant for runtime tests")
class TestRoomCo2(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.hass = Mock()
        self.state = State(ENTITY, "813", ATTRS)
        self.hass.states.get.return_value = self.state
        self.entry = Mock()
        self.entry.options = {"room_co2": {"42": ENTITY}}
        self.entry.runtime_data.data = parse_feed({
            "schemaVersion": 1,
            "aquariums": [
                {"id": 42, "name": "Reef", "canImportRoomCo2": True, "measurements": []},
                {"id": 43, "name": "Shared", "canImportRoomCo2": False, "measurements": []},
                {"id": 44, "name": "Legacy", "measurements": []},
            ],
        })
        self.hass.config_entries.async_get_known_entry.return_value = self.entry

    def test_uploads_are_off_until_configured(self):
        self.entry.options = {}
        room_co2.setup_room_co2(self.hass, self.entry)
        self.entry.async_create_background_task.assert_not_called()
        self.entry.async_on_unload.assert_not_called()

    async def test_select_owned_tank_and_clear_mapping(self):
        flow = RoomCo2OptionsFlow()
        flow.hass = self.hass
        flow.handler = "account"
        form = await flow.async_step_init()
        schema = form["data_schema"]
        self.assertEqual(schema({"aquarium": "42"}), {"aquarium": "42"})
        import voluptuous as vol
        for tank in ("43", "44"):
            with self.assertRaises(vol.Invalid):
                schema({"aquarium": tank})
        sensor = await flow.async_step_init({"aquarium": "42"})
        self.assertEqual(sensor["data_schema"]({}), {})
        selected = await flow.async_step_sensor({"entity_id": ENTITY})
        self.assertEqual(selected["data"], self.entry.options)
        self.hass.states.get.return_value = State("sensor.water", "30", {})
        invalid = await flow.async_step_sensor({"entity_id": "sensor.water"})
        self.assertEqual(invalid["errors"], {"entity_id": "invalid_sensor"})
        cleared = await flow.async_step_sensor({})
        self.assertEqual(cleared["data"], {"room_co2": {}})

    def test_skips_stale_invalid_unavailable_and_wrong_units(self):
        now = dt_util.utcnow()
        self.assertIsNone(room_co2.sample(self.state, now + timedelta(hours=2)))
        self.assertIsNone(room_co2.sample(None, now))
        for value in ["unavailable", "unknown", "nan", "inf", "-5", "0", "1000001"]:
            self.assertIsNone(room_co2.sample(State(ENTITY, value, ATTRS), dt_util.utcnow()))
        for attrs in [dict(ATTRS, device_class="carbon_monoxide"), dict(ATTRS, unit_of_measurement="ppb")]:
            self.assertIsNone(room_co2.sample(State(ENTITY, "401", attrs), dt_util.utcnow()))

    async def test_upload_preserves_timestamp_retries_and_skips_replays(self):
        send = AsyncMock(side_effect=[AquaticLogConnectionError("timeout"), None])
        self.entry.runtime_data.api.async_send_room_co2 = send
        self.entry.options["room_co2"]["43"] = ENTITY
        with patch.object(room_co2, "async_track_time_interval") as timer, patch.object(
            room_co2.asyncio, "sleep", new_callable=AsyncMock
        ):
            room_co2.setup_room_co2(self.hass, self.entry)
            await self.entry.async_create_background_task.call_args.args[1]
            timer.call_args.args[1](dt_util.utcnow())
            await self.entry.async_create_background_task.call_args.args[1]
            self.entry.async_on_unload.assert_called_once_with(timer.return_value)
        self.assertEqual(send.await_count, 2)
        send.assert_awaited_with(42, int(self.state.last_reported.timestamp() * 1000), 813.0)

    async def test_only_time_and_ppm_leave_home_assistant(self):
        received = []

        async def accept(request):
            received.append(await request.json())
            return web.Response(status=204)

        app = web.Application()
        app.router.add_post("/api/aquarium/42/room-co2", accept)
        async with TestServer(app) as server, ClientSession() as session:
            api = AquaticLogApi(session, str(server.make_url("/")), "user", "pass")
            await api.async_send_room_co2(42, 1234567890123, 525)
        self.assertEqual(received, [{"measuredAt": 1234567890123, "ppm": 525}])
