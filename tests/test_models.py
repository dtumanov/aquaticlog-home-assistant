"""Dependency-free tests for the AquaticLog Home Assistant feed parser."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import unittest

MODELS_PATH = (
    Path(__file__).parents[1]
    / "custom_components"
    / "aquaticlog"
    / "models.py"
)
SPEC = importlib.util.spec_from_file_location("aquaticlog_models", MODELS_PATH)
assert SPEC is not None and SPEC.loader is not None
MODELS = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODELS
SPEC.loader.exec_module(MODELS)


class ParseFeedTest(unittest.TestCase):

    def test_parses_aquariums_and_latest_measurements(self) -> None:
        data = MODELS.parse_feed(
            {
                "schemaVersion": 1,
                "generatedAt": "2026-08-30T12:20:00Z",
                "aquariums": [
                    {
                        "id": 42,
                        "name": " Display Reef ",
                        "type": "Saltwater",
                        "measurements": [
                            {
                                "kind": "Temperature",
                                "value": 78.4,
                                "unit": "F",
                                "measuredAt": "2026-08-30T12:15:00Z",
                                "origin": "Apex",
                                "warning": "Above your preferred range",
                            }
                        ],
                    }
                ],
            }
        )

        self.assertEqual("Display Reef", data.aquariums[42].name)
        reading = data.measurements[(42, "Temperature")]
        self.assertEqual(78.4, reading.value)
        self.assertEqual("F", reading.unit)
        self.assertEqual("Apex", reading.origin)
        self.assertEqual("Above your preferred range", reading.warning)

    def test_skips_malformed_rows_without_losing_the_aquarium(self) -> None:
        data = MODELS.parse_feed(
            {
                "schemaVersion": 1,
                "aquariums": [
                    {
                        "id": 42,
                        "name": "Reef",
                        "type": "Saltwater",
                        "measurements": [
                            {"kind": "Temperature", "value": True, "unit": "F"},
                            {"kind": "pH", "value": "8.2", "unit": "pH"},
                            None,
                        ],
                    }
                ]
            }
        )

        self.assertIn(42, data.aquariums)
        self.assertEqual({}, data.measurements)

    def test_rejects_a_non_feed_response(self) -> None:
        with self.assertRaisesRegex(ValueError, "aquariums list"):
            MODELS.parse_feed({"message": "login page"})

    def test_rejects_an_unsupported_schema(self) -> None:
        with self.assertRaisesRegex(ValueError, "unsupported schema"):
            MODELS.parse_feed({"schemaVersion": 2, "aquariums": []})


if __name__ == "__main__":
    unittest.main()
