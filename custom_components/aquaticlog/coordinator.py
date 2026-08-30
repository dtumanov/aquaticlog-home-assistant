"""Data update coordinator for AquaticLog."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    AquaticLogApi,
    AquaticLogAuthenticationError,
    AquaticLogConnectionError,
    AquaticLogInvalidResponseError,
    AquaticLogSubscriptionError,
)
from .const import DOMAIN, SCAN_INTERVAL
from .models import AquaticLogData

_LOGGER = logging.getLogger(__name__)


class AquaticLogCoordinator(DataUpdateCoordinator[AquaticLogData]):
    """Coordinate the single account-level AquaticLog poll."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        api: AquaticLogApi,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
            always_update=False,
        )
        self.api = api

    async def _async_update_data(self) -> AquaticLogData:
        try:
            return await self.api.async_get_parameters()
        except AquaticLogAuthenticationError as err:
            raise ConfigEntryAuthFailed from err
        except (
            AquaticLogConnectionError,
            AquaticLogInvalidResponseError,
            AquaticLogSubscriptionError,
        ) as err:
            raise UpdateFailed(str(err)) from err
