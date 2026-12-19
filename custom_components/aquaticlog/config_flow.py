"""Config flow for AquaticLog."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.const import CONF_PASSWORD, CONF_URL, CONF_USERNAME, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import (
    AquaticLogApi,
    AquaticLogAuthenticationError,
    AquaticLogConnectionError,
    AquaticLogInvalidResponseError,
    AquaticLogSubscriptionError,
)
from .const import CONF_ROOM_CO2, DEFAULT_URL, DOMAIN
from .room_co2 import is_co2_sensor

_LOGGER = logging.getLogger(__name__)


def normalize_base_url(value: str) -> str:
    """Normalize a server URL and accept an accidentally included /api suffix."""
    parsed = urlsplit(value.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("A complete HTTP or HTTPS URL is required")
    if parsed.query or parsed.fragment:
        raise ValueError("The server URL cannot contain a query or fragment")

    path = parsed.path.rstrip("/")
    if path.endswith("/api"):
        path = path[:-4]
    return urlunsplit((parsed.scheme, parsed.netloc, path, "", "")).rstrip("/")


async def validate_input(hass: HomeAssistant, data: dict[str, Any]) -> None:
    """Verify that AquaticLog accepts the supplied credentials."""
    session = async_get_clientsession(
        hass, verify_ssl=data.get(CONF_VERIFY_SSL, True)
    )
    api = AquaticLogApi(
        session,
        data[CONF_URL],
        data[CONF_USERNAME],
        data[CONF_PASSWORD],
    )
    await api.async_get_parameters()


class AquaticLogConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle an AquaticLog config flow."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        return RoomCo2OptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle setup initiated by the user."""
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                user_input[CONF_URL] = normalize_base_url(user_input[CONF_URL])
                user_input[CONF_USERNAME] = user_input[CONF_USERNAME].strip()
                if not user_input[CONF_USERNAME]:
                    raise AquaticLogAuthenticationError(
                        "An AquaticLog username or email is required"
                    )
                await validate_input(self.hass, user_input)
            except ValueError:
                errors[CONF_URL] = "invalid_url"
            except AquaticLogAuthenticationError:
                errors["base"] = "invalid_auth"
            except AquaticLogSubscriptionError:
                errors["base"] = "pro_required"
            except AquaticLogConnectionError:
                errors["base"] = "cannot_connect"
            except AquaticLogInvalidResponseError:
                errors["base"] = "invalid_response"
            except Exception:  # noqa: BLE001 - config flows must show a safe UI error
                _LOGGER.exception("Unexpected error validating AquaticLog")
                errors["base"] = "unknown"
            else:
                unique_id = (
                    f"{user_input[CONF_URL]}|{user_input[CONF_USERNAME].casefold()}"
                )
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=user_input[CONF_USERNAME], data=user_input
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_URL, default=DEFAULT_URL): str,
                vol.Required(CONF_USERNAME): str,
                vol.Required(CONF_PASSWORD): str,
                vol.Required(CONF_VERIFY_SSL, default=True): bool,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reauth(
        self, _entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Start reauthentication after the server rejects a password."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Validate and store a replacement password."""
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()

        if user_input is not None:
            updated_data = {**entry.data, CONF_PASSWORD: user_input[CONF_PASSWORD]}
            try:
                await validate_input(self.hass, updated_data)
            except AquaticLogAuthenticationError:
                errors["base"] = "invalid_auth"
            except AquaticLogSubscriptionError:
                errors["base"] = "pro_required"
            except AquaticLogConnectionError:
                errors["base"] = "cannot_connect"
            except AquaticLogInvalidResponseError:
                errors["base"] = "invalid_response"
            except Exception:  # noqa: BLE001 - config flows must show a safe UI error
                _LOGGER.exception("Unexpected error reconnecting AquaticLog")
                errors["base"] = "unknown"
            else:
                return self.async_update_reload_and_abort(
                    entry, data_updates=updated_data
                )

        schema = vol.Schema({vol.Required(CONF_PASSWORD): str})
        return self.async_show_form(
            step_id="reauth_confirm", data_schema=schema, errors=errors
        )


class RoomCo2OptionsFlow(config_entries.OptionsFlowWithReload):
    """Map one CO2 entity per owned aquarium, reusing a sensor across tanks if desired."""

    _tank_id: str

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        coordinator = getattr(self.config_entry, "runtime_data", None)
        if coordinator is None or coordinator.data is None:
            return self.async_abort(reason="not_loaded")
        tanks = coordinator.data.aquariums
        choices = [
            selector.SelectOptionDict(value=str(t.id), label=f"{t.name} (#{t.id})")
            for t in tanks.values() if t.can_import_room_co2
        ]
        if not choices:
            return self.async_abort(reason="no_aquariums")
        if user_input is not None:
            self._tank_id = user_input["aquarium"]
            return await self.async_step_sensor()
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Required("aquarium"): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=choices)
                )
            }),
        )

    async def async_step_sensor(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        tank = self.config_entry.runtime_data.data.aquariums.get(int(self._tank_id))
        if tank is None or not tank.can_import_room_co2:
            return self.async_abort(reason="no_aquariums")
        options = dict(self.config_entry.options)
        mappings = dict(options.get(CONF_ROOM_CO2, {}))
        errors = {}
        if user_input is not None:
            entity_id = user_input.get("entity_id")
            if entity_id and not is_co2_sensor(self.hass.states.get(entity_id)):
                errors["entity_id"] = "invalid_sensor"
            else:
                if entity_id:
                    mappings[self._tank_id] = entity_id
                else:
                    mappings.pop(self._tank_id, None)
                options[CONF_ROOM_CO2] = mappings
                return self.async_create_entry(title="", data=options)

        schema = vol.Schema({
            vol.Optional("entity_id"): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="sensor", device_class="carbon_dioxide")
            )
        })
        return self.async_show_form(
            step_id="sensor",
            description_placeholders={"aquarium": tank.name},
            data_schema=self.add_suggested_values_to_schema(
                schema, {"entity_id": mappings[self._tank_id]} if self._tank_id in mappings else {}
            ),
            errors=errors,
        )
