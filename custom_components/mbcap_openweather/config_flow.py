"""Config flow for MB-CAP OpenWeather Publisher."""
from __future__ import annotations

import re
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_NAME
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import OpenWeatherAuthError, OpenWeatherClient, OpenWeatherError
from .const import (
    CONF_ALTITUDE, CONF_API_KEY, CONF_EXTERNAL_ID, CONF_HUMIDITY_ENTITY,
    CONF_INTERVAL, CONF_LATITUDE, CONF_LONGITUDE, CONF_STATION_ID,
    CONF_STATION_NAME, CONF_TEMP_ENTITY, DEFAULT_HUMIDITY_ENTITY,
    DEFAULT_INTERVAL, DEFAULT_STATION_NAME, DEFAULT_TEMP_ENTITY, DOMAIN,
    MAX_INTERVAL, MIN_INTERVAL,
)


def _external_id(name: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", name.strip()).strip("_")
    return (slug or "MB_CAP_WEATHER").upper()[:32]


class MBcapOpenWeatherConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle setup through the UI."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        if self._async_current_entries():
            return self.async_abort(reason="already_configured")

        errors = {}
        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            station_name = user_input[CONF_STATION_NAME].strip()
            external_id = _external_id(station_name)
            session = async_get_clientsession(self.hass)
            client = OpenWeatherClient(session, api_key)
            try:
                stations = await client.get_stations()
                existing = next(
                    (item for item in (stations or []) if item.get("external_id") == external_id), None
                )
                if existing:
                    station_id = existing.get("id") or existing.get("ID")
                else:
                    result = await client.create_station({
                        "external_id": external_id,
                        "name": station_name,
                        "latitude": float(user_input[CONF_LATITUDE]),
                        "longitude": float(user_input[CONF_LONGITUDE]),
                        "altitude": float(user_input[CONF_ALTITUDE]),
                    })
                    station_id = (result or {}).get("ID") or (result or {}).get("id")
                if not station_id:
                    errors["base"] = "no_station_id"
                else:
                    data = dict(user_input)
                    data[CONF_API_KEY] = api_key
                    data[CONF_EXTERNAL_ID] = external_id
                    data[CONF_STATION_ID] = station_id
                    await self.async_set_unique_id(external_id.lower())
                    self._abort_if_unique_id_configured()
                    return self.async_create_entry(title=station_name, data=data)
            except OpenWeatherAuthError:
                errors["base"] = "invalid_auth_or_access"
            except OpenWeatherError:
                errors["base"] = "cannot_connect"
            except (ValueError, TypeError):
                errors["base"] = "invalid_location"

        schema = vol.Schema({
            vol.Required(CONF_API_KEY): str,
            vol.Required(CONF_STATION_NAME, default=DEFAULT_STATION_NAME): str,
            vol.Required(CONF_LATITUDE, default=self.hass.config.latitude): vol.All(vol.Coerce(float), vol.Range(min=-90, max=90)),
            vol.Required(CONF_LONGITUDE, default=self.hass.config.longitude): vol.All(vol.Coerce(float), vol.Range(min=-180, max=180)),
            vol.Optional(CONF_ALTITUDE, default=0): vol.Coerce(float),
            vol.Required(CONF_TEMP_ENTITY, default=DEFAULT_TEMP_ENTITY): str,
            vol.Required(CONF_HUMIDITY_ENTITY, default=DEFAULT_HUMIDITY_ENTITY): str,
            vol.Required(CONF_INTERVAL, default=DEFAULT_INTERVAL): vol.All(vol.Coerce(int), vol.Range(min=MIN_INTERVAL, max=MAX_INTERVAL)),
        })
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)
