"""AquaticLog parameter sensors."""

from __future__ import annotations

import hashlib
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_URL, CONF_USERNAME, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    ATTR_MEASUREMENT_TIME,
    ATTR_SOURCE,
    ATTR_WARNING,
    DOMAIN,
)
from .coordinator import AquaticLogCoordinator
from .models import MeasurementData, MeasurementKey

UNIT_MAP = {
    "C": UnitOfTemperature.CELSIUS,
    "F": UnitOfTemperature.FAHRENHEIT,
    "meqL": "meq/L",
    "mgL": "mg/L",
    "ugL": "µg/L",
    "uS": "µS",
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up parameter sensors and discover newly logged kinds later."""
    coordinator: AquaticLogCoordinator = entry.runtime_data
    known_keys: set[MeasurementKey] = set()

    @callback
    def async_add_new_entities() -> None:
        new_keys = sorted(set(coordinator.data.measurements) - known_keys)
        if not new_keys:
            return
        known_keys.update(new_keys)
        async_add_entities(
            AquaticLogParameterSensor(coordinator, entry, key) for key in new_keys
        )

    async_add_new_entities()
    entry.async_on_unload(coordinator.async_add_listener(async_add_new_entities))


class AquaticLogParameterSensor(
    CoordinatorEntity[AquaticLogCoordinator], SensorEntity
):
    """The latest value for one aquarium parameter kind."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:test-tube"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: AquaticLogCoordinator,
        entry: ConfigEntry,
        key: MeasurementKey,
    ) -> None:
        super().__init__(coordinator, context=key)
        self._entry = entry
        self._key = key
        self._last_measurement = coordinator.data.measurements[key]
        self._last_aquarium = coordinator.data.aquariums[key[0]]
        self._attr_name = self._last_measurement.kind

        account_key = hashlib.sha256(
            f"{entry.data[CONF_URL]}|{entry.data[CONF_USERNAME].casefold()}".encode()
        ).hexdigest()[:16]
        self._account_key = account_key
        self._attr_unique_id = (
            f"{account_key}_{key[0]}_{self._last_measurement.kind.casefold()}"
        )

    @property
    def available(self) -> bool:
        """Mark a reading unavailable when it ages out of the Dashboard feed."""
        return super().available and self._key in self.coordinator.data.measurements

    @property
    def native_value(self) -> float | None:
        """Return the current parameter value."""
        measurement = self.coordinator.data.measurements.get(self._key)
        return measurement.value if measurement is not None else None

    @property
    def native_unit_of_measurement(self) -> str | None:
        """Return a Home Assistant-friendly version of the AquaticLog unit."""
        measurement = self.coordinator.data.measurements.get(
            self._key, self._last_measurement
        )
        if measurement.unit is None:
            return None
        return UNIT_MAP.get(measurement.unit, measurement.unit)

    @property
    def device_class(self) -> SensorDeviceClass | None:
        """Enable Home Assistant's temperature unit conversion when applicable."""
        is_temperature_unit = self.native_unit_of_measurement in (
            UnitOfTemperature.CELSIUS,
            UnitOfTemperature.FAHRENHEIT,
        )
        if self._last_measurement.kind == "Temperature" and is_temperature_unit:
            return SensorDeviceClass.TEMPERATURE
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return useful Dashboard context without exposing measurement comments."""
        measurement = self.coordinator.data.measurements.get(
            self._key, self._last_measurement
        )
        attributes: dict[str, Any] = {}
        if measurement.measured_at is not None:
            attributes[ATTR_MEASUREMENT_TIME] = measurement.measured_at
        if measurement.origin is not None:
            attributes[ATTR_SOURCE] = measurement.origin
        if measurement.warning is not None:
            attributes[ATTR_WARNING] = measurement.warning
        return attributes

    @property
    def device_info(self) -> DeviceInfo:
        """Group every parameter under its aquarium device."""
        aquarium = self.coordinator.data.aquariums.get(
            self._key[0], self._last_aquarium
        )
        return DeviceInfo(
            identifiers={(DOMAIN, f"{self._account_key}_{self._key[0]}")},
            name=aquarium.name,
            manufacturer="AquaticLog",
            model=aquarium.aquarium_type,
            configuration_url=f"{self._entry.data[CONF_URL]}/aquariums/{self._key[0]}",
        )

    @callback
    def _handle_coordinator_update(self) -> None:
        measurement: MeasurementData | None = self.coordinator.data.measurements.get(
            self._key
        )
        if measurement is not None:
            self._last_measurement = measurement
        if aquarium := self.coordinator.data.aquariums.get(self._key[0]):
            self._last_aquarium = aquarium
        super()._handle_coordinator_update()
