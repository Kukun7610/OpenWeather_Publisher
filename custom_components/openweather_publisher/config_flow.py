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
    SENSOR_FIELDS, OPENWEATHER_FIELDS, WEATHER_UNDERGROUND_FIELDS, WINDY_FIELDS, WEATHERCLOUD_FIELDS, PWSWEATHER_FIELDS, CWOP_FIELDS,
    CONF_ALTITUDE, CONF_API_KEY, CONF_EXTERNAL_ID, CONF_INTERVAL,
    CONF_LATITUDE, CONF_LONGITUDE, CONF_STATION_ID, CONF_STATION_NAME,
    CONF_PLATFORMS, CONF_WU_INTERVAL, CONF_WU_STATION_ID,
    CONF_WU_STATION_KEY, CONF_WINDY_STATION_ID, CONF_WINDY_PASSWORD,
    CONF_WINDY_INTERVAL, CONF_WC_WID, CONF_WC_KEY, CONF_WC_INTERVAL,
    CONF_PWS_STATION_ID, CONF_PWS_STATION_KEY, CONF_PWS_INTERVAL,
    CONF_CWOP_STATION_ID, CONF_CWOP_LATITUDE, CONF_CWOP_LONGITUDE, CONF_CWOP_INTERVAL,
    DEFAULT_INTERVAL, DEFAULT_STATION_NAME,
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
                {"value": "windy", "label": "Windy Stations"},
                {"value": "weathercloud", "label": "Weathercloud"},
                {"value": "pwsweather", "label": "PWSWeather"},
                {"value": "cwop", "label": "CWOP"},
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
        # Always ask for a destination, including on first install. This keeps
        # every platform available as a first-class independent publisher.
        return await self.async_step_add_platform(user_input)

    async def async_step_add_platform(self, user_input=None):
        """Choose which additional destination to configure."""
        if user_input is not None:
            steps = {
                "openweather": self.async_step_openweather,
                "weatherunderground": self.async_step_weatherunderground,
                "windy": self.async_step_windy,
                "weathercloud": self.async_step_weathercloud,
                "pwsweather": self.async_step_pwsweather,
                "cwop": self.async_step_cwop,
            }
            return await steps[user_input["platform"]]()
        schema = vol.Schema({
            vol.Required("platform"): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        {"value": "openweather", "label": "OpenWeather"},
                        {"value": "weatherunderground", "label": "Weather Underground"},
                        {"value": "windy", "label": "Windy Stations"},
                        {"value": "weathercloud", "label": "Weathercloud"},
                        {"value": "pwsweather", "label": "PWSWeather"},
                        {"value": "cwop", "label": "CWOP"},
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


    async def async_step_windy(self, user_input=None):
        """Connect a Windy station using its station ID and station password."""
        errors = {}
        if user_input is not None:
            station_id = user_input[CONF_WINDY_STATION_ID].strip()
            password = user_input[CONF_WINDY_PASSWORD].strip()
            if not station_id or not password:
                errors["base"] = "invalid_windy_credentials"
            elif any(entry.data.get(CONF_WINDY_STATION_ID) == station_id for entry in self._async_current_entries()):
                return self.async_abort(reason="station_already_added")
            else:
                self._windy_setup_data = {**user_input, CONF_WINDY_STATION_ID: station_id,
                                          CONF_WINDY_PASSWORD: password, CONF_PLATFORMS: ["windy"]}
                return await self.async_step_windy_measurements()
        schema = vol.Schema({
            vol.Required(CONF_WINDY_STATION_ID): str,
            vol.Required(CONF_WINDY_PASSWORD): str,
            vol.Required(CONF_WINDY_INTERVAL, default=5): vol.All(vol.Coerce(int), vol.Range(min=5, max=MAX_INTERVAL)),
        })
        return self.async_show_form(step_id="windy", data_schema=schema, errors=errors)

    async def async_step_windy_measurements(self, user_input=None):
        if user_input is not None:
            data = {**self._windy_setup_data, **user_input}
            sid = data[CONF_WINDY_STATION_ID]
            await self.async_set_unique_id(f"windy_{sid.lower()}")
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=f"Windy {sid}", data=data)
        return self.async_show_form(step_id="windy_measurements", data_schema=vol.Schema(
            _sensor_schema({}, prefix="windy", selected_fields=WINDY_FIELDS)))

    async def async_step_weathercloud(self, user_input=None):
        """Connect a Weathercloud device using its WID and key."""
        errors = {}
        if user_input is not None:
            wid, key = user_input[CONF_WC_WID].strip(), user_input[CONF_WC_KEY].strip()
            if not wid or not key:
                errors["base"] = "invalid_weathercloud_credentials"
            elif any(entry.data.get(CONF_WC_WID) == wid for entry in self._async_current_entries()):
                return self.async_abort(reason="station_already_added")
            else:
                self._wc_setup_data = {**user_input, CONF_WC_WID: wid, CONF_WC_KEY: key,
                                       CONF_PLATFORMS: ["weathercloud"]}
                return await self.async_step_weathercloud_measurements()
        schema = vol.Schema({
            vol.Required(CONF_WC_WID): str,
            vol.Required(CONF_WC_KEY): str,
            vol.Required(CONF_WC_INTERVAL, default=10): vol.All(vol.Coerce(int), vol.Range(min=10, max=MAX_INTERVAL)),
        })
        return self.async_show_form(step_id="weathercloud", data_schema=schema, errors=errors)

    async def async_step_weathercloud_measurements(self, user_input=None):
        if user_input is not None:
            data = {**self._wc_setup_data, **user_input}
            wid = data[CONF_WC_WID]
            await self.async_set_unique_id(f"weathercloud_{wid.lower()}")
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=f"Weathercloud {wid}", data=data)
        return self.async_show_form(step_id="weathercloud_measurements", data_schema=vol.Schema(
            _sensor_schema({}, prefix="wc", selected_fields=WEATHERCLOUD_FIELDS)))


    async def async_step_pwsweather(self, user_input=None):
        """Configure an independent PWSWeather publisher."""
        errors = {}
        if user_input is not None:
            station_id = user_input[CONF_PWS_STATION_ID].strip()
            station_key = user_input[CONF_PWS_STATION_KEY].strip()
            if not station_id or not station_key:
                errors["base"] = "invalid_pwsweather_credentials"
            elif any(entry.data.get(CONF_PWS_STATION_ID) == station_id for entry in self._async_current_entries()):
                return self.async_abort(reason="station_already_added")
            else:
                self._pws_setup_data = {**user_input, CONF_PWS_STATION_ID: station_id,
                                        CONF_PWS_STATION_KEY: station_key, CONF_PLATFORMS: ["pwsweather"]}
                return await self.async_step_pwsweather_measurements()
        schema = vol.Schema({
            vol.Required(CONF_PWS_STATION_ID): str,
            vol.Required(CONF_PWS_STATION_KEY): str,
            vol.Required(CONF_PWS_INTERVAL, default=5): vol.All(vol.Coerce(int), vol.Range(min=1, max=MAX_INTERVAL)),
        })
        return self.async_show_form(step_id="pwsweather", data_schema=schema, errors=errors)

    async def async_step_pwsweather_measurements(self, user_input=None):
        if user_input is not None:
            data = {**self._pws_setup_data, **user_input}
            sid = data[CONF_PWS_STATION_ID]
            await self.async_set_unique_id(f"pwsweather_{sid.lower()}")
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=f"PWSWeather {sid}", data=data)
        return self.async_show_form(step_id="pwsweather_measurements", data_schema=vol.Schema(
            _sensor_schema({}, prefix="pws", selected_fields=PWSWEATHER_FIELDS)))

    async def async_step_cwop(self, user_input=None):
        """Configure CWOP APRS-IS station identity and location."""
        errors = {}
        if user_input is not None:
            sid = user_input[CONF_CWOP_STATION_ID].strip().upper()
            if not re.fullmatch(r"[A-Z]{2}\d{4}", sid):
                errors["base"] = "invalid_cwop_station_id"
            elif any(entry.data.get(CONF_CWOP_STATION_ID, "").upper() == sid for entry in self._async_current_entries()):
                return self.async_abort(reason="station_already_added")
            else:
                self._cwop_setup_data = {**user_input, CONF_CWOP_STATION_ID: sid, CONF_PLATFORMS: ["cwop"]}
                return await self.async_step_cwop_measurements()
        schema = vol.Schema({
            vol.Required(CONF_CWOP_STATION_ID): str,
            vol.Required(CONF_CWOP_LATITUDE, default=self.hass.config.latitude): vol.All(vol.Coerce(float), vol.Range(min=-90, max=90)),
            vol.Required(CONF_CWOP_LONGITUDE, default=self.hass.config.longitude): vol.All(vol.Coerce(float), vol.Range(min=-180, max=180)),
            vol.Required(CONF_CWOP_INTERVAL, default=5): vol.All(vol.Coerce(int), vol.Range(min=5, max=MAX_INTERVAL)),
        })
        return self.async_show_form(step_id="cwop", data_schema=schema, errors=errors)

    async def async_step_cwop_measurements(self, user_input=None):
        if user_input is not None:
            data = {**self._cwop_setup_data, **user_input}
            sid = data[CONF_CWOP_STATION_ID]
            await self.async_set_unique_id(f"cwop_{sid.lower()}")
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=f"CWOP {sid}", data=data)
        return self.async_show_form(step_id="cwop_measurements", data_schema=vol.Schema(
            _sensor_schema({}, prefix="cwop", selected_fields=CWOP_FIELDS)))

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
        platform = next((p for p in ("openweather", "weatherunderground", "windy", "weathercloud", "pwsweather", "cwop") if p in platforms), "openweather")
        definitions = {
            "openweather": (CONF_INTERVAL, "ow", OPENWEATHER_FIELDS, 1),
            "weatherunderground": (CONF_WU_INTERVAL, "wu", WEATHER_UNDERGROUND_FIELDS, 1),
            "windy": (CONF_WINDY_INTERVAL, "windy", WINDY_FIELDS, 5),
            "weathercloud": (CONF_WC_INTERVAL, "wc", WEATHERCLOUD_FIELDS, 10),
            "pwsweather": (CONF_PWS_INTERVAL, "pws", PWSWEATHER_FIELDS, 1),
            "cwop": (CONF_CWOP_INTERVAL, "cwop", CWOP_FIELDS, 5),
        }
        interval_key, prefix, allowed, min_interval = definitions[platform]
        if user_input is not None:
            return self.async_create_entry(title="", data={**self.config_entry.options, **user_input})
        fields = {
            _interval_default(interval_key, {**current, interval_key: max(min_interval, int(current.get(interval_key, 10 if platform == "weathercloud" else 5)))}):
                vol.All(vol.Coerce(int), vol.Range(min=min_interval, max=MAX_INTERVAL))
        }
        fields.update(_sensor_schema(current, prefix=prefix, legacy=(platform == "openweather"), selected_fields=allowed))
        return self.async_show_form(step_id="init", data_schema=vol.Schema(fields))
