"""Constants for the AquaticLog integration."""

from datetime import timedelta

DOMAIN = "aquaticlog"
DEFAULT_URL = "https://aquaticlog.com"
API_PATH = "/api/integrations/home-assistant"
SCAN_INTERVAL = timedelta(minutes=10)
INTEGRATION_VERSION = "0.2.0"

CONF_ROOM_CO2 = "room_co2"

ATTR_MEASUREMENT_TIME = "measurement_time"
ATTR_SOURCE = "source"
ATTR_WARNING = "warning"
