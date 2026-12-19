"""Async client for the AquaticLog Home Assistant API."""

from __future__ import annotations

from typing import Any

from aiohttp import BasicAuth, ClientError, ClientSession, ClientTimeout

from .const import API_PATH, INTEGRATION_VERSION
from .models import AquaticLogData, parse_feed

REQUEST_TIMEOUT = ClientTimeout(total=20)


class AquaticLogError(Exception):
    """Base exception for AquaticLog API errors."""


class AquaticLogAuthenticationError(AquaticLogError):
    """Raised when AquaticLog rejects the supplied credentials."""


class AquaticLogSubscriptionError(AquaticLogError):
    """Raised when the account does not include Home Assistant access."""


class AquaticLogConnectionError(AquaticLogError):
    """Raised when the AquaticLog service cannot be reached."""


class AquaticLogInvalidResponseError(AquaticLogError):
    """Raised when AquaticLog returns an unexpected response."""


class AquaticLogApi:
    """Small AquaticLog API client."""

    def __init__(
        self,
        session: ClientSession,
        base_url: str,
        username: str,
        password: str,
    ) -> None:
        self._session = session
        self.base_url = base_url.rstrip("/")
        self._auth = BasicAuth(username, password)

    async def async_get_parameters(self) -> AquaticLogData:
        """Fetch the latest Dashboard parameter readings."""
        try:
            async with self._session.get(
                f"{self.base_url}{API_PATH}",
                auth=self._auth,
                headers={
                    "Accept": "application/json",
                    "User-Agent": f"Home Assistant AquaticLog/{INTEGRATION_VERSION}",
                },
                timeout=REQUEST_TIMEOUT,
            ) as response:
                if response.status == 401:
                    raise AquaticLogAuthenticationError(
                        "Invalid AquaticLog credentials"
                    )
                if response.status == 403:
                    raise AquaticLogSubscriptionError(
                        "AquaticLog Pro is required for Home Assistant"
                    )
                if response.status >= 400:
                    raise AquaticLogConnectionError(
                        f"AquaticLog returned HTTP {response.status}"
                    )
                try:
                    payload: Any = await response.json(content_type=None)
                except (TypeError, ValueError) as err:
                    raise AquaticLogInvalidResponseError(
                        "AquaticLog returned invalid JSON"
                    ) from err
        except AquaticLogError:
            raise
        except (TimeoutError, ClientError) as err:
            raise AquaticLogConnectionError("Unable to reach AquaticLog") from err

        try:
            return parse_feed(payload)
        except ValueError as err:
            raise AquaticLogInvalidResponseError(str(err)) from err

    async def async_send_room_co2(
        self, aquarium_id: int, measured_at: int, ppm: float
    ) -> None:
        """Forward only the selected ppm value and its original report time."""
        try:
            async with self._session.post(
                f"{self.base_url}/api/aquarium/{aquarium_id}/room-co2",
                auth=self._auth,
                headers={"User-Agent": f"Home Assistant AquaticLog/{INTEGRATION_VERSION}"},
                json={"measuredAt": measured_at, "ppm": ppm},
                timeout=REQUEST_TIMEOUT,
                allow_redirects=False,
            ) as response:
                if response.status >= 500 or response.status == 429:
                    raise AquaticLogConnectionError(f"Server returned HTTP {response.status}")
                if response.status != 204:
                    raise AquaticLogError(f"Upload rejected (HTTP {response.status})")
        except (TimeoutError, ClientError) as err:
            raise AquaticLogConnectionError("Could not reach AquaticLog") from err
