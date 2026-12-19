"""Opt-in forwarding of room air readings, independent of aquarium sensor polling."""

from __future__ import annotations

import asyncio
from datetime import datetime
import logging
import math

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_DEVICE_CLASS,
    ATTR_UNIT_OF_MEASUREMENT,
    CONCENTRATION_PARTS_PER_MILLION,
)
from homeassistant.core import HomeAssistant, State, callback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from .api import AquaticLogConnectionError, AquaticLogError
from .const import CONF_ROOM_CO2, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)


def is_co2_sensor(state: State | None) -> bool:
    """Only allow CO2 concentrations in air, never CO or a water parameter."""
    return (
        state is not None
        and state.domain == "sensor"
        and state.attributes.get(ATTR_DEVICE_CLASS) == SensorDeviceClass.CO2
        and state.attributes.get(ATTR_UNIT_OF_MEASUREMENT) == CONCENTRATION_PARTS_PER_MILLION
    )


def sample(state: State | None, now: datetime) -> tuple[int, float] | None:
    """Use the report time even if several reports have the same concentration."""
    if state is None or not is_co2_sensor(state):
        return None
    if not 0 <= (now - state.last_reported).total_seconds() <= 3600:
        return None
    try:
        ppm = float(state.state)
    except ValueError:
        return None
    if not math.isfinite(ppm) or not 0 < ppm <= 1_000_000:
        return None
    return int(state.last_reported.timestamp() * 1000), ppm


@callback
def setup_room_co2(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Keep uploads running even for aquariums without any parameter entities."""
    mappings = entry.options.get(CONF_ROOM_CO2, {})
    if not mappings:
        return
    coordinator = entry.runtime_data
    sent: dict[str, int] = {}
    running = asyncio.Lock()

    async def send(tank_id: int, reading: tuple[int, float]) -> None:
        try:
            await coordinator.api.async_send_room_co2(tank_id, *reading)
        except AquaticLogConnectionError:
            await asyncio.sleep(10)
            await coordinator.api.async_send_room_co2(tank_id, *reading)

    async def upload() -> None:
        if running.locked():
            return
        async with running:
            for tank_id, entity_id in mappings.items():
                tank = coordinator.data.aquariums.get(int(tank_id))
                if not tank or not tank.can_import_room_co2:
                    continue
                reading = sample(hass.states.get(entity_id), dt_util.utcnow())
                if reading is None or reading[0] <= sent.get(tank_id, 0):
                    continue
                try:
                    await send(tank.id, reading)
                except AquaticLogError as err:
                    _LOGGER.warning("Room CO2 upload failed for aquarium %s: %s", tank_id, err)
                else:
                    sent[tank_id] = reading[0]

    @callback
    def schedule(_now: datetime) -> None:
        entry.async_create_background_task(hass, upload(), "AquaticLog room CO2 upload")

    entry.async_on_unload(async_track_time_interval(hass, schedule, SCAN_INTERVAL))
    schedule(dt_util.utcnow())
