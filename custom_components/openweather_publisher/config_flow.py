"""Config flow and options flow for OpenWeather Publisher."""
from __future__ import annotations

import re
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers import selector

from .api import OpenWeatherAuthError, OpenWeatherClient, OpenWeatherError
from .const import (
    SENSOR_FIELDS,
    CONF_ALTITUDE, CONF_API_KEY, CONF_EXTERNAL_ID, CONF_HUMIDITY_ENTITY,
    CONF_INTERVAL, CONF_LATITUDE, CONF_LONGITUDE, CONF_STATION_ID,
    CONF_STATION_NAME, CONF_TEMP_ENTITY, DEFAULT_HUMIDITY_ENTITY,
    DEFAULT_INTERVAL, DEFAULT_STATION_NAME, DEFAULT_TEMP_ENTITY, DOMAIN,
    MAX_INTERVAL, MIN_INTERVAL,
)


def _external_id(name: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", name.strip()).strip("_")
    return (slug or "MB_CAP_WEATHER").upper()[:32]


def _sensor_selector():
    """Allow users to map any Home Assistant sensor entity."""
    return selector.EntitySelector(
        selector.EntitySelectorConfig(domain="sensor", multiple=False)
    )


def _sensor_schema(current=None):
    """Build optional source-entity selectors for all supported fields."""
    current = current or {}
    fields = {}
    for field, (label, _device_class, _unit) in SENSOR_FIELDS.items():
        default = current.get(field)
        if field == "temperature":
            default = default or current.get("temperature_entity") or DEFAULT_TEMP_ENTITY
        elif field == "humidity":
            default = default or current.get("humidity_entity") or DEFAULT_HUMIDITY_ENTITY
        key = vol.Optional(field, default=default) if default else vol.Optional(field)
        fields[key] = _sensor_selector()
    return fields


class OpenWeatherPublisherConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle initial setup."""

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
                # The API currently wraps station records in {"value": [...], "Count": n}.
                station_items = stations.get("value", []) if isinstance(stations, dict) else stations
                if not isinstance(station_items, list):
                    station_items = []
                existing = next(
                    (item for item in station_items
                     if isinstance(item, dict) and item.get("external_id") == external_id),
                    None,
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
                    data[CONF_STATION_ID] = str(station_id)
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
            **_sensor_schema({"temperature": DEFAULT_TEMP_ENTITY, "humidity": DEFAULT_HUMIDITY_ENTITY}),
            vol.Required(CONF_INTERVAL, default=DEFAULT_INTERVAL): vol.All(vol.Coerce(int), vol.Range(min=MIN_INTERVAL, max=MAX_INTERVAL)),
        })
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return OpenWeatherPublisherOptionsFlow(config_entry)


class OpenWeatherPublisherOptionsFlow(config_entries.OptionsFlow):
    """Allow changing source entities and publishing interval after setup."""

    def __init__(self, config_entry):
        self.config_entry = config_entry

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current = {**self.config_entry.data, **self.config_entry.options}
        schema = vol.Schema({
            **_sensor_schema(current),
            vol.Required(CONF_INTERVAL, default=current.get(CONF_INTERVAL, DEFAULT_INTERVAL)): vol.All(vol.Coerce(int), vol.Range(min=MIN_INTERVAL, max=MAX_INTERVAL)),
        })
        return self.async_show_form(step_id="init", data_schema=schema)
