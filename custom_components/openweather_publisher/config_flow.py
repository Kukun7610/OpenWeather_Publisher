"""Config flow for multi-platform OpenWeather Publisher."""
from __future__ import annotations

import re
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers import selector

from .api import OpenWeatherAuthError, OpenWeatherClient, OpenWeatherError
from .const import (
    CONF_ALTITUDE, CONF_API_KEY, CONF_EXTERNAL_ID, CONF_INTERVAL,
    CONF_LATITUDE, CONF_LONGITUDE, CONF_PLATFORMS, CONF_STATION_ID,
    CONF_STATION_NAME, CONF_WU_INTERVAL, CONF_WU_STATION_ID,
    CONF_WU_STATION_KEY, DEFAULT_INTERVAL, DEFAULT_STATION_NAME, DOMAIN,
    MAX_INTERVAL, MIN_INTERVAL, SENSOR_FIELDS,
)


def _external_id(name: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", name.strip()).strip("_")
    return (slug or "WEATHER_STATION").upper()[:32]


def _sensor_selector():
    return selector.EntitySelector(
        selector.EntitySelectorConfig(domain="sensor", multiple=False)
    )


def _sensor_schema(prefix: str, current=None):
    current = current or {}
    fields = {}
    for field, (_label, _device_class, _unit) in SENSOR_FIELDS.items():
        key_name = f"{prefix}_{field}"
        old_key = field if prefix == "ow" else key_name
        default = current.get(key_name, current.get(old_key))
        key = vol.Optional(key_name, default=default) if default else vol.Optional(key_name)
        fields[key] = _sensor_selector()
    return fields


def _interval_key(key: str, current=None):
    return vol.Required(key, default=current or DEFAULT_INTERVAL)


def _interval_validator():
    return vol.All(vol.Coerce(int), vol.Range(min=MIN_INTERVAL, max=MAX_INTERVAL))


class OpenWeatherPublisherConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Configure one or both publishing platforms."""

    VERSION = 2

    def __init__(self):
        self._platforms = []
        self._data = {}

    async def async_step_user(self, user_input=None):
        if self._async_current_entries():
            return self.async_abort(reason="already_configured")

        if user_input is not None:
            self._platforms = user_input[CONF_PLATFORMS]
            if not self._platforms:
                return self.async_show_form(
                    step_id="user",
                    data_schema=self._platform_schema(),
                    errors={"base": "select_platform"},
                )
            if "openweather" in self._platforms:
                return await self.async_step_openweather()
            return await self.async_step_weather_underground()

        return self.async_show_form(step_id="user", data_schema=self._platform_schema())

    @staticmethod
    def _platform_schema():
        return vol.Schema({
            vol.Required(CONF_PLATFORMS):
                selector.SelectSelector(selector.SelectSelectorConfig(
                    options=[
                        {"value": "openweather", "label": "OpenWeather"},
                        {"value": "weatherunderground", "label": "Weather Underground"},
                    ],
                    multiple=True,
                    mode=selector.SelectSelectorMode.LIST,
                ))
        })

    async def async_step_openweather(self, user_input=None):
        errors = {}
        if user_input is not None:
            api_key = user_input["api_key"].strip()
            station_name = user_input["station_name"].strip()
            external_id = _external_id(station_name)
            client = OpenWeatherClient(async_get_clientsession(self.hass), api_key)
            try:
                stations = await client.get_stations()
                items = stations.get("value", []) if isinstance(stations, dict) else stations
                if not isinstance(items, list):
                    items = []
                existing = next(
                    (item for item in items if isinstance(item, dict)
                     and item.get("external_id") == external_id),
                    None,
                )
                if existing:
                    station_id = existing.get("id") or existing.get("ID")
                else:
                    result = await client.create_station({
                        "external_id": external_id,
                        "name": station_name,
                        "latitude": float(user_input["latitude"]),
                        "longitude": float(user_input["longitude"]),
                        "altitude": float(user_input["altitude"]),
                    })
                    station_id = (result or {}).get("ID") or (result or {}).get("id")
                if not station_id:
                    errors["base"] = "no_station_id"
                else:
                    self._data.update({
                        "openweather_enabled": True,
                        "api_key": api_key,
                        "station_name": station_name,
                        "external_id": external_id,
                        "station_id": str(station_id),
                        "latitude": float(user_input["latitude"]),
                        "longitude": float(user_input["longitude"]),
                        "altitude": float(user_input["altitude"]),
                        "interval": int(user_input["interval"]),
                    })
                    return await self.async_step_openweather_sensors()
            except OpenWeatherAuthError:
                errors["base"] = "invalid_auth_or_access"
            except OpenWeatherError:
                errors["base"] = "cannot_connect"
            except (ValueError, TypeError):
                errors["base"] = "invalid_location"

        schema = vol.Schema({
            vol.Required("api_key"): str,
            vol.Required("station_name", default=DEFAULT_STATION_NAME): str,
            vol.Required("latitude", default=self.hass.config.latitude): vol.All(vol.Coerce(float), vol.Range(min=-90, max=90)),
            vol.Required("longitude", default=self.hass.config.longitude): vol.All(vol.Coerce(float), vol.Range(min=-180, max=180)),
            vol.Optional("altitude", default=0): vol.Coerce(float),
            _interval_key("interval"): _interval_validator(),
        })
        return self.async_show_form(step_id="openweather", data_schema=schema, errors=errors)

    async def async_step_openweather_sensors(self, user_input=None):
        if user_input is not None:
            self._data.update(user_input)
            if "weatherunderground" in self._platforms:
                return await self.async_step_weather_underground()
            return self._finish_entry()
        return self.async_show_form(
            step_id="openweather_sensors",
            data_schema=vol.Schema(_sensor_schema("ow")),
        )

    async def async_step_weather_underground(self, user_input=None):
        if user_input is not None:
            self._data.update({
                "weatherunderground_enabled": True,
                CONF_WU_STATION_ID: user_input[CONF_WU_STATION_ID].strip(),
                CONF_WU_STATION_KEY: user_input[CONF_WU_STATION_KEY].strip(),
                CONF_WU_INTERVAL: int(user_input[CONF_WU_INTERVAL]),
            })
            return await self.async_step_weather_underground_sensors()

        schema = vol.Schema({
            vol.Required(CONF_WU_STATION_ID): str,
            vol.Required(CONF_WU_STATION_KEY): str,
            _interval_key(CONF_WU_INTERVAL): _interval_validator(),
        })
        return self.async_show_form(step_id="weather_underground", data_schema=schema)

    async def async_step_weather_underground_sensors(self, user_input=None):
        if user_input is not None:
            self._data.update(user_input)
            return self._finish_entry()
        return self.async_show_form(
            step_id="weather_underground_sensors",
            data_schema=vol.Schema(_sensor_schema("wu")),
        )

    def _finish_entry(self):
        title = "Multi-Platform Weather Publisher"
        if self._platforms == ["openweather"]:
            title = "OpenWeather Publisher"
        elif self._platforms == ["weatherunderground"]:
            title = "Weather Underground Publisher"
        return self.async_create_entry(title=title, data=self._data | {
            CONF_PLATFORMS: self._platforms,
        })

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return OpenWeatherPublisherOptionsFlow(config_entry)


class OpenWeatherPublisherOptionsFlow(config_entries.OptionsFlow):
    """Edit independent sensor mappings and intervals."""

    def __init__(self, config_entry):
        self.config_entry = config_entry

    async def async_step_init(self, user_input=None):
        current = {**self.config_entry.data, **self.config_entry.options}
        enabled = current.get(CONF_PLATFORMS)
        if enabled is None:
            enabled = ["openweather"] if current.get("api_key") else []
            if current.get(CONF_WU_STATION_ID):
                enabled.append("weatherunderground")

        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        fields = {}
        if "openweather" in enabled:
            fields.update(_sensor_schema("ow", current))
            fields[_interval_key("interval", current.get("interval"))] = _interval_validator()
        if "weatherunderground" in enabled:
            fields.update(_sensor_schema("wu", current))
            fields[_interval_key(CONF_WU_INTERVAL, current.get(CONF_WU_INTERVAL))] = _interval_validator()
        return self.async_show_form(step_id="init", data_schema=vol.Schema(fields))
