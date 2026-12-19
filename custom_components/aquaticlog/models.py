"""Typed models and response parsing for AquaticLog."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any

MeasurementKey = tuple[int, str]
SCHEMA_VERSION = 1


@dataclass(frozen=True, slots=True)
class MeasurementData:
    """One latest aquarium parameter reading."""

    aquarium_id: int
    kind: str
    value: float
    unit: str | None
    measured_at: str | None
    origin: str | None
    warning: str | None

    @property
    def key(self) -> MeasurementKey:
        """Return the stable lookup key for this reading."""
        return (self.aquarium_id, self.kind)


@dataclass(frozen=True, slots=True)
class AquariumData:
    """Aquarium identity exposed as a Home Assistant device."""

    id: int
    name: str
    aquarium_type: str | None
    can_import_room_co2: bool = False


@dataclass(frozen=True, slots=True)
class AquaticLogData:
    """One complete coordinator snapshot."""

    schema_version: int
    generated_at: str | None
    aquariums: dict[int, AquariumData]
    measurements: dict[MeasurementKey, MeasurementData]


def parse_feed(payload: Any) -> AquaticLogData:
    """Validate and normalize the Home Assistant feed."""
    if not isinstance(payload, dict) or not isinstance(payload.get("aquariums"), list):
        raise ValueError("AquaticLog response does not contain an aquariums list")
    if payload.get("schemaVersion") != SCHEMA_VERSION:
        raise ValueError("AquaticLog response uses an unsupported schema version")

    generated_at = _optional_string(payload.get("generatedAt"))
    aquariums: dict[int, AquariumData] = {}
    measurements: dict[MeasurementKey, MeasurementData] = {}

    for raw_aquarium in payload["aquariums"]:
        if not isinstance(raw_aquarium, dict):
            continue

        aquarium_id = raw_aquarium.get("id")
        name = raw_aquarium.get("name")
        raw_measurements = raw_aquarium.get("measurements")
        if (
            not isinstance(aquarium_id, int)
            or isinstance(aquarium_id, bool)
            or not isinstance(name, str)
            or not name.strip()
            or not isinstance(raw_measurements, list)
        ):
            continue

        aquariums[aquarium_id] = AquariumData(
            id=aquarium_id,
            name=name.strip(),
            aquarium_type=_optional_string(raw_aquarium.get("type")),
            can_import_room_co2=raw_aquarium.get("canImportRoomCo2") is True,
        )

        for raw_measurement in raw_measurements:
            measurement = _parse_measurement(aquarium_id, raw_measurement)
            if measurement is not None:
                # If legacy data contains same-time duplicates, the last row in
                # the server's deterministic order wins.
                measurements[measurement.key] = measurement

    return AquaticLogData(
        schema_version=SCHEMA_VERSION,
        generated_at=generated_at,
        aquariums=aquariums,
        measurements=measurements,
    )


def _parse_measurement(
    aquarium_id: int, raw_measurement: Any
) -> MeasurementData | None:
    if not isinstance(raw_measurement, dict):
        return None

    kind = raw_measurement.get("kind")
    value = raw_measurement.get("value")
    if (
        not isinstance(kind, str)
        or not kind.strip()
        or not isinstance(value, (int, float))
        or isinstance(value, bool)
        or not math.isfinite(value)
    ):
        return None

    return MeasurementData(
        aquarium_id=aquarium_id,
        kind=kind.strip(),
        value=float(value),
        unit=_optional_string(raw_measurement.get("unit")),
        measured_at=_optional_string(raw_measurement.get("measuredAt")),
        origin=_optional_string(raw_measurement.get("origin")),
        warning=_optional_string(raw_measurement.get("warning")),
    )


def _optional_string(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value or None
