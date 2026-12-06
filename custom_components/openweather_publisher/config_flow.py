"""Config flow and options flow for OpenWeather Publisher."""
from __future__ import annotations

import re
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import OpenWeatherAuthError, OpenWeatherClient, OpenWeatherError
from .const import (
    SENSOR_FIELDS, OPENWEATHER_FIELDS, WEATHER_UNDERGROUND_FIELDS,
    CONF_ALTITUDE, CONF_API_KEY, CONF_EXTERNAL_ID, CONF_INTERVAL,
    CONF_LATITUDE, CONF_LONGITUDE, CONF_STATION_ID, CONF_STATION_NAME,
    CONF_PLATFORMS, CONF_WU_INTERVAL, CONF_WU_STATION_ID,
    CONF_WU_STATION_KEY, DEFAULT_INTERVAL, DEFAULT_STATION_NAME,
    DOMAIN, MAX_INTERVAL, MIN_INTERVAL,
)


def _external_id(name: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", name.strip()).strip("_")
    return (slug or "MB_CAP_WEATHER").upper()[:32]


def _sensor_selector():
    return selector.EntitySelector(
        selector.EntitySelectorConfig(domain="sensor", multiple=False)
    )


def _sensor_schema(current=None, prefix="ow", legacy=False, selected_fields=None):
    """Build optional, independent entity mappings for each destination."""
    current = current or {}
    fields = {}
    for field in (selected_fields or SENSOR_FIELDS):
        key_name = field if legacy else f"{prefix}_{field}"
        default = current.get(key_name)
        if prefix == "ow" and not default:
            default = current.get(f"ow_{field}")
        if prefix == "ow" and not default and field in ("temperature", "humidity"):
            default = current.get(f"{field}_entity")
        key = vol.Optional(key_name, default=default) if default else vol.Optional(key_name)
        fields[key] = _sensor_selector()
    return fields


def _interval_default(key, current):
    return vol.Required(key, default=int(current.get(key, DEFAULT_INTERVAL)))


def _platform_selector(default):
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=[
                {"value": "openweather", "label": "OpenWeather"},
                {"value": "weatherunderground", "label": "Weather Underground"},
            ],
            multiple=True,
            mode=selector.SelectSelectorMode.LIST,
        )
    )


class OpenWeatherPublisherConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle initial setup and additional publisher configurations."""

    VERSION = 2

    async def async_step_user(self, user_input=None):
        # Do not block the whole integration just because an entry already
        # exists. A second Add Integration flow can add the other destination
        # (or another station) as a separate config entry.
        if self._async_current_entries():
            return await self.async_step_add_platform()
        return await self.async_step_openweather(user_input)

    async def async_step_add_platform(self, user_input=None):
        """Choose which additional destination to configure."""
        if user_input is not None:
            if user_input["platform"] == "weatherunderground":
                return await self.async_step_weatherunderground()
            return await self.async_step_openweather()
        schema = vol.Schema({
            vol.Required("platform"): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        {"value": "openweather", "label": "OpenWeather"},
                        {"value": "weatherunderground", "label": "Weather Underground"},
                    ],
                    multiple=False,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            )
        })
        return self.async_show_form(step_id="add_platform", data_schema=schema)

    async def async_step_openweather(self, user_input=None):
        """Connect/register an OpenWeather station, then map sensors."""
        errors = {}
        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            station_name = user_input[CONF_STATION_NAME].strip()
            external_id = _external_id(station_name)
            if any(entry.data.get(CONF_EXTERNAL_ID) == external_id
                   for entry in self._async_current_entries()):
                return self.async_abort(reason="station_already_added")
            client = OpenWeatherClient(async_get_clientsession(self.hass), api_key)
            try:
                stations = await client.get_stations()
                items = stations.get("value", []) if isinstance(stations, dict) else stations
                if not isinstance(items, list):
                    items = []
                existing = next((item for item in items if isinstance(item, dict)
                                 and item.get("external_id") == external_id), None)
                if existing:
                    station_id = existing.get("id") or existing.get("ID")
                else:
                    result = await client.create_station({
                        "external_id": external_id, "name": station_name,
                        "latitude": float(user_input[CONF_LATITUDE]),
                        "longitude": float(user_input[CONF_LONGITUDE]),
                        "altitude": float(user_input[CONF_ALTITUDE]),
                    })
                    station_id = (result or {}).get("ID") or (result or {}).get("id")
                if not station_id:
                    errors["base"] = "no_station_id"
                else:
                    self._ow_setup_data = dict(user_input)
                    self._ow_setup_data.update({
                        CONF_API_KEY: api_key, CONF_EXTERNAL_ID: external_id,
                        CONF_STATION_ID: str(station_id), CONF_PLATFORMS: ["openweather"],
                    })
                    return await self.async_step_ow_measurements()
            except OpenWeatherAuthError:
                errors["base"] = "invalid_auth_or_access"
            except OpenWeatherError:
                errors["base"] = "cannot_connect"
            except (ValueError, TypeError):
                errors["base"] = "invalid_location"

        schema = vol.Schema({
            vol.Required(CONF_API_KEY): str,
            vol.Required(CONF_STATION_NAME, default=DEFAULT_STATION_NAME): str,
            vol.Required(CONF_LATITUDE, default=self.hass.config.latitude):
                vol.All(vol.Coerce(float), vol.Range(min=-90, max=90)),
            vol.Required(CONF_LONGITUDE, default=self.hass.config.longitude):
                vol.All(vol.Coerce(float), vol.Range(min=-180, max=180)),
            vol.Optional(CONF_ALTITUDE, default=0): vol.Coerce(float),
        })
        return self.async_show_form(step_id="openweather", data_schema=schema, errors=errors)

    async def async_step_ow_measurements(self, user_input=None):
        """Select OpenWeather measurements after station registration."""
        if user_input is not None:
            data = {**getattr(self, "_ow_setup_data", {}), **user_input}
            station_name = data[CONF_STATION_NAME]
            external_id = data[CONF_EXTERNAL_ID]
            await self.async_set_unique_id(f"openweather_{external_id.lower()}")
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=station_name, data=data)
        fields = _sensor_schema({}, prefix="ow", legacy=True, selected_fields=OPENWEATHER_FIELDS)
        fields[_interval_default(CONF_INTERVAL, {})] = vol.All(
            vol.Coerce(int), vol.Range(min=MIN_INTERVAL, max=MAX_INTERVAL)
        )
        return self.async_show_form(step_id="ow_measurements", data_schema=vol.Schema(fields))

    async def async_step_weatherunderground(self, user_input=None):
        """Create an independent Weather Underground PWS config entry."""
        errors = {}
        if user_input is not None:
            station_id = user_input[CONF_WU_STATION_ID].strip()
            station_key = user_input[CONF_WU_STATION_KEY].strip()
            if any(
                entry.data.get(CONF_WU_STATION_ID) == station_id
                for entry in self._async_current_entries()
            ):
                return self.async_abort(reason="station_already_added")
            if not station_id or not station_key:
                errors["base"] = "invalid_wu_credentials"
            else:
                unique_id = f"weatherunderground_{station_id.lower()}"
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()
                data = dict(user_input)
                data[CONF_WU_STATION_ID] = station_id
                data[CONF_WU_STATION_KEY] = station_key
                self._wu_setup_data = dict(user_input)
                return await self.async_step_wu_measurements()

        schema = vol.Schema({
            vol.Required(CONF_WU_STATION_ID): str,
            vol.Required(CONF_WU_STATION_KEY): str,
            _interval_default(CONF_WU_INTERVAL, {}): vol.All(
                vol.Coerce(int), vol.Range(min=MIN_INTERVAL, max=MAX_INTERVAL)
            ),
        })
        return self.async_show_form(
            step_id="weatherunderground", data_schema=schema, errors=errors
        )

    async def async_step_wu_measurements(self, user_input=None):
        """Select Weather Underground measurements in a dedicated step."""
        if user_input is not None:
            data = {**getattr(self, "_wu_setup_data", {}), **user_input}
            station_id = data[CONF_WU_STATION_ID].strip()
            data[CONF_WU_STATION_ID] = station_id
            data[CONF_WU_STATION_KEY] = data[CONF_WU_STATION_KEY].strip()
            data[CONF_PLATFORMS] = ["weatherunderground"]
            await self.async_set_unique_id(f"weatherunderground_{station_id.lower()}")
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=f"Weather Underground {station_id}", data=data)
        schema = vol.Schema(_sensor_schema({}, prefix="wu", selected_fields=WEATHER_UNDERGROUND_FIELDS))
        return self.async_show_form(step_id="wu_measurements", data_schema=schema)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return OpenWeatherPublisherOptionsFlow(config_entry)


class OpenWeatherPublisherOptionsFlow(config_entries.OptionsFlow):
    """Edit one publisher with platform-specific, readable measurement choices."""

    def __init__(self, config_entry):
        self.config_entry = config_entry

    async def async_step_init(self, user_input=None):
        current = {**self.config_entry.data, **self.config_entry.options}
        platforms = current.get(CONF_PLATFORMS) or ["openweather"]
        platform = "weatherunderground" if "weatherunderground" in platforms else "openweather"
        fields = {}
        if platform == "openweather":
            if user_input is not None:
                merged = {**self.config_entry.data, **self.config_entry.options, **user_input}
                return self.async_create_entry(title="", data=merged)
            fields[_interval_default(CONF_INTERVAL, current)] = vol.All(
                vol.Coerce(int), vol.Range(min=MIN_INTERVAL, max=MAX_INTERVAL)
            )
            fields.update(_sensor_schema(current, prefix="ow", legacy=True,
                                          selected_fields=OPENWEATHER_FIELDS))
        else:
            if user_input is not None:
                merged = {**self.config_entry.data, **self.config_entry.options, **user_input}
                return self.async_create_entry(title="", data=merged)
            fields[_interval_default(CONF_WU_INTERVAL, current)] = vol.All(
                vol.Coerce(int), vol.Range(min=MIN_INTERVAL, max=MAX_INTERVAL)
            )
            fields.update(_sensor_schema(current, prefix="wu", legacy=False,
                                          selected_fields=WEATHER_UNDERGROUND_FIELDS))
        # Preserve all existing values not shown on this platform's form.
        if user_input is not None:
            merged = {**self.config_entry.options, **user_input}
            return self.async_create_entry(title="", data=merged)
        return self.async_show_form(step_id="init", data_schema=vol.Schema(fields))
