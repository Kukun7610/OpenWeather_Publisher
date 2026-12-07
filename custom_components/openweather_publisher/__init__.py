"""Publish selected Home Assistant weather sensors to four weather networks."""
from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from .api import (
    OpenWeatherAuthError, OpenWeatherClient, OpenWeatherError,
    PublisherAuthError, PublisherError, WeatherUndergroundClient, WindyClient, WeathercloudClient,
)
from .const import (
    CONF_API_KEY, CONF_INTERVAL, CONF_PLATFORMS, CONF_STATION_ID,
    CONF_WU_INTERVAL, CONF_WU_STATION_ID, CONF_WU_STATION_KEY,
    DOMAIN, PLATFORMS, SENSOR_FIELDS, OPENWEATHER_FIELDS, WEATHER_UNDERGROUND_FIELDS,
    WINDY_FIELDS, WEATHERCLOUD_FIELDS, CONF_WINDY_STATION_ID, CONF_WINDY_PASSWORD,
    CONF_WINDY_INTERVAL, CONF_WC_WID, CONF_WC_KEY, CONF_WC_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)


def _refresh_diagnostics(runtime: dict) -> None:
    """Update only entities that Home Assistant has fully attached."""
    for entity in tuple(runtime.get("entities", ())):
        if getattr(entity, "hass", None) is not None and getattr(entity, "entity_id", None):
            entity.async_write_ha_state()


def _enabled_platforms(config: dict) -> list[str]:
    configured = config.get(CONF_PLATFORMS)
    if configured is None:
        configured = []
        if config.get(CONF_API_KEY) and config.get(CONF_STATION_ID):
            configured.append("openweather")
        if config.get(CONF_WU_STATION_ID) and config.get(CONF_WU_STATION_KEY):
            configured.append("weatherunderground")
        if config.get(CONF_WINDY_STATION_ID) and config.get(CONF_WINDY_PASSWORD):
            configured.append("windy")
        if config.get(CONF_WC_WID) and config.get(CONF_WC_KEY):
            configured.append("weathercloud")
    return [
        platform for platform in ("openweather", "weatherunderground", "windy", "weathercloud")
        if platform in configured
    ]


def _selected_entity(config: dict, prefix: str, field: str):
    """Resolve per-platform entity mapping with v1.4.1 compatibility."""
    keys = [f"{prefix}_{field}"]
    if prefix == "ow":
        keys.extend((field, "temperature_entity" if field == "temperature" else
                     "humidity_entity" if field == "humidity" else ""))
    for key in keys:
        value = config.get(key) if key else None
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate v1.4.1 entries while preserving existing OpenWeather settings."""
    if entry.version < 2:
        migrated = dict(entry.data)
        migrated.setdefault(CONF_PLATFORMS, ["openweather"])
        hass.config_entries.async_update_entry(entry, data=migrated, version=2)
        _LOGGER.info("Migrated OpenWeather Publisher entry to version 2")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up runtime state before forwarding sensor platform setup."""
    session = async_get_clientsession(hass)
    config = {**entry.data, **entry.options}
    enabled = _enabled_platforms(config)

    runtime = {"platforms": {}, "entities": []}
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = runtime

    if "openweather" in enabled:
        if not config.get(CONF_API_KEY) or not config.get(CONF_STATION_ID):
            _LOGGER.error("OpenWeather is enabled but its API key or Station ID is missing.")
            enabled.remove("openweather")
        else:
            runtime["platforms"]["openweather"] = {
                "client": OpenWeatherClient(session, config[CONF_API_KEY]),
                "status": "Waiting for first upload",
                "last_upload": None, "last_attempt": None, "last_error": None,
                "last_http_status": None, "last_measurement": {},
                "selected_entities": {}, "upload_count": 0, "failure_count": 0,
            }

    if "weatherunderground" in enabled:
        if not config.get(CONF_WU_STATION_ID) or not config.get(CONF_WU_STATION_KEY):
            _LOGGER.error("Weather Underground is enabled but PWS credentials are missing.")
            enabled.remove("weatherunderground")
        else:
            runtime["platforms"]["weatherunderground"] = {
                "client": WeatherUndergroundClient(
                    session, config[CONF_WU_STATION_ID], config[CONF_WU_STATION_KEY]
                ),
                "status": "Waiting for first upload",
                "last_upload": None, "last_attempt": None, "last_error": None,
                "last_http_status": None, "last_response": None,
                "last_measurement": {}, "selected_entities": {},
                "upload_count": 0, "failure_count": 0,
            }

    if "windy" in enabled:
        runtime["platforms"]["windy"] = {
            "client": WindyClient(session, config[CONF_WINDY_STATION_ID], config[CONF_WINDY_PASSWORD]),
            "status": "Waiting for first upload", "last_upload": None, "last_attempt": None,
            "last_error": None, "last_http_status": None, "last_measurement": {},
            "selected_entities": {}, "upload_count": 0, "failure_count": 0,
        }

    if "weathercloud" in enabled:
        runtime["platforms"]["weathercloud"] = {
            "client": WeathercloudClient(session, config[CONF_WC_WID], config[CONF_WC_KEY]),
            "status": "Waiting for first upload", "last_upload": None, "last_attempt": None,
            "last_error": None, "last_http_status": None, "last_measurement": {},
            "selected_entities": {}, "upload_count": 0, "failure_count": 0,
        }

    async def collect(prefix: str, allowed_fields=None):
        values, selected, missing, invalid = {}, {}, [], []
        if allowed_fields is None:
            allowed_fields = {
                "ow": OPENWEATHER_FIELDS, "wu": WEATHER_UNDERGROUND_FIELDS,
                "windy": WINDY_FIELDS, "wc": WEATHERCLOUD_FIELDS,
            }[prefix]
        for field in allowed_fields:
            label, _device_class, _unit = SENSOR_FIELDS[field]
            entity_id = _selected_entity(config, prefix, field)
            if not entity_id:
                continue
            selected[field] = entity_id
            state = hass.states.get(entity_id)
            if state is None:
                missing.append(f"{label} ({entity_id}): entity not found")
                continue
            if state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                missing.append(f"{label} ({entity_id}): {state.state}")
                continue
            try:
                value = float(state.state)
                if field == "humidity" and not 0 <= value <= 100:
                    raise ValueError("humidity must be between 0 and 100%")
                if field == "wind_deg" and not 0 <= value <= 360:
                    raise ValueError("wind direction must be between 0 and 360 degrees")
                if field == "wind_deg" and prefix == "wc" and value > 359:
                    raise ValueError("Weathercloud wind direction must be between 0 and 359 degrees")
                if field == "pressure" and value <= 0:
                    raise ValueError("pressure must be greater than zero")
                if field in ("soil_moisture", "leaf_wetness", "indoor_humidity") and not 0 <= value <= 100:
                    raise ValueError(f"{label} must be between 0 and 100%")
                if field == "wind_direction_avg_2m" and not 0 <= value <= 360:
                    raise ValueError("wind direction must be between 0 and 360 degrees")
                if field in (
                    "wind_speed", "wind_gust", "rain_1h", "rain_6h", "rain_24h",
                    "snow_1h", "snow_6h", "snow_24h", "visibility_distance",
                    "uv", "solar_radiation", "soil_moisture", "leaf_wetness",
                    "wind_speed_avg_2m", "wind_gust_10m", "rain_daily",
                    "aq_pm25", "aq_pm10", "aq_ozone", "aq_co", "aq_no", "aq_no2", "aq_so2",
                    "et_daily", "rain_rate", "aqi", "noise", "power_supply", "station_battery",
                    "soil_moisture_cb", "leaf_wetness_index",
                ) and value < 0:
                    raise ValueError(f"{label} cannot be negative")
                weathercloud_limits = {
                    "temperature": (-40, 60), "dew_point": (-40, 60),
                    "indoor_temperature": (-40, 60), "humidity": (0, 100),
                    "indoor_humidity": (0, 100), "pressure": (900, 1100),
                    "wind_speed": (0, 60), "wind_deg": (0, 359),
                    "rain_daily": (0, 1000), "rain_rate": (0, 100),
                    "et_daily": (0, 100), "solar_radiation": (0, 2000),
                    "uv": (0, 16), "soil_moisture_cb": (0, 200),
                    "leaf_wetness_index": (0, 15), "aqi": (0, 500),
                    "aq_pm25": (0, 2000), "aq_pm10": (0, 5000),
                    "aq_co": (0, 10000), "aq_no": (0, 2000),
                    "aq_no2": (0, 2000), "aq_so2": (0, 2000),
                    "aq_ozone": (0, 2000), "noise": (0, 120),
                    "power_supply": (0, 24), "station_battery": (0, 24),
                }
                if prefix == "wc" and field in weathercloud_limits:
                    lower, upper = weathercloud_limits[field]
                    if not lower <= value <= upper:
                        raise ValueError(f"{label} must be between {lower} and {upper}")
                values[field] = round(value, 2)
            except (ValueError, TypeError) as err:
                invalid.append(f"{label} ({entity_id}): invalid numeric value ({err})")
        return values, selected, missing, invalid

    async def publish_openweather(_now=None):
        state = runtime["platforms"].get("openweather")
        if state is None:
            return
        values, selected, missing, invalid = await collect("ow")
        state.update(
            last_attempt=dt_util.utcnow(), selected_entities=selected,
            last_measurement=values, last_http_status=None,
        )
        if not values:
            state.update(
                status="No valid measurements",
                last_error="; ".join(missing + invalid) or
                "No OpenWeather source entities are selected. Open Configure to select sensors.",
            )
            _LOGGER.warning("OpenWeather upload skipped: no valid measurements; details=%s", state["last_error"])
            _refresh_diagnostics(runtime)
            return
        measurement = {
            "station_id": config[CONF_STATION_ID],
            "dt": int(dt_util.utcnow().timestamp()),
            **values,
        }
        try:
            status = await state["client"].send_measurement(measurement)
            state.update(
                status="Upload accepted", last_upload=dt_util.utcnow(),
                last_http_status=status, last_error="; ".join(missing + invalid) or None,
                upload_count=state["upload_count"] + 1,
            )
            _LOGGER.info("OpenWeather upload accepted (HTTP %s); fields=%s", status, list(values))
        except (OpenWeatherAuthError, OpenWeatherError) as err:
            state.update(
                status="Upload failed", last_error=str(err),
                failure_count=state["failure_count"] + 1,
            )
            _LOGGER.warning("OpenWeather upload failed: %s", err)
        _refresh_diagnostics(runtime)

    def weather_underground_payload(values: dict) -> dict:
        payload = {}
        if "temperature" in values:
            payload["tempf"] = round(values["temperature"] * 9 / 5 + 32, 2)
        if "humidity" in values:
            payload["humidity"] = values["humidity"]
        if "pressure" in values:
            payload["baromin"] = round(values["pressure"] * 0.0295299830714, 3)
        if "wind_speed" in values:
            payload["windspeedmph"] = round(values["wind_speed"] * 2.2369362921, 2)
        if "wind_gust" in values:
            payload["windgustmph"] = round(values["wind_gust"] * 2.2369362921, 2)
        if "wind_deg" in values:
            payload["winddir"] = values["wind_deg"]
        if "rain_1h" in values:
            payload["rainin"] = round(values["rain_1h"] / 25.4, 3)
        if "dew_point" in values:
            payload["dewptf"] = round(values["dew_point"] * 9 / 5 + 32, 2)
        if "visibility_distance" in values:
            payload["visibility"] = round(values["visibility_distance"] / 1.852, 2)
        if "uv" in values:
            payload["UV"] = values["uv"]
        if "solar_radiation" in values:
            payload["solarradiation"] = values["solar_radiation"]
        if "soil_temperature" in values:
            payload["soiltempf"] = round(values["soil_temperature"] * 9 / 5 + 32, 2)
        if "soil_moisture" in values:
            payload["soilmoisture"] = values["soil_moisture"]
        if "leaf_wetness" in values:
            payload["leafwetness"] = values["leaf_wetness"]
        if "indoor_temperature" in values:
            payload["indoortempf"] = round(values["indoor_temperature"] * 9 / 5 + 32, 2)
        if "indoor_humidity" in values:
            payload["indoorhumidity"] = values["indoor_humidity"]
        if "wind_speed_avg_2m" in values:
            payload["windspdmph_avg2m"] = round(values["wind_speed_avg_2m"] * 2.2369362921, 2)
        if "wind_direction_avg_2m" in values:
            payload["winddir_avg2m"] = values["wind_direction_avg_2m"]
        if "wind_gust_10m" in values:
            payload["windgustmph_10m"] = round(values["wind_gust_10m"] * 2.2369362921, 2)
        if "rain_daily" in values:
            payload["dailyrainin"] = round(values["rain_daily"] / 25.4, 3)
        pollution_fields = {
            "aq_pm25": "AqPM2.5", "aq_pm10": "AqPM10", "aq_ozone": "AqOZONE",
            "aq_co": "AqCO", "aq_no": "AqNO", "aq_no2": "AqNO2T", "aq_so2": "AqSO2",
        }
        for source, target in pollution_fields.items():
            if source in values:
                payload[target] = values[source]
        return payload

    async def publish_weather_underground(_now=None):
        state = runtime["platforms"].get("weatherunderground")
        if state is None:
            return
        values, selected, missing, invalid = await collect("wu")
        state.update(
            last_attempt=dt_util.utcnow(), selected_entities=selected,
            last_measurement=values, last_http_status=None,
        )
        payload = weather_underground_payload(values)
        if not payload:
            state.update(
                status="No valid measurements",
                last_error="; ".join(missing + invalid) or
                "No supported Weather Underground source entities are selected.",
            )
            _LOGGER.warning("Weather Underground upload skipped: no valid measurements; details=%s", state["last_error"])
            _refresh_diagnostics(runtime)
            return
        payload["dateutc"] = dt_util.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        try:
            response = await state["client"].send_observation(payload)
            state.update(
                status="Upload successful", last_upload=dt_util.utcnow(),
                last_http_status=200, last_response=response,
                last_error="; ".join(missing + invalid) or None,
                upload_count=state["upload_count"] + 1,
            )
            _LOGGER.info("Weather Underground upload successful; fields=%s", list(payload))
        except (PublisherAuthError, PublisherError) as err:
            state.update(
                status="Upload failed", last_error=str(err),
                failure_count=state["failure_count"] + 1,
            )
            _LOGGER.warning("Weather Underground upload failed: %s", err)
        _refresh_diagnostics(runtime)

    async def publish_windy(_now=None):
        state = runtime["platforms"].get("windy")
        if state is None:
            return
        values, selected, missing, invalid = await collect("windy", WINDY_FIELDS)
        state.update(last_attempt=dt_util.utcnow(), selected_entities=selected, last_measurement=values, last_http_status=None)
        payload = {"ts": int(dt_util.utcnow().timestamp())}
        for source, target in (("temperature", "temp"), ("humidity", "rh"), ("wind_speed", "wind"),
                               ("wind_deg", "winddir"), ("wind_gust", "gust"), ("dew_point", "dewpoint"),
                               ("uv", "uv"), ("rain_daily", "precip")):
            if source in values:
                payload[target] = values[source]
        if "pressure" in values:
            payload["mbar"] = values["pressure"]
        if len(payload) == 1:
            state.update(status="No valid measurements", last_error="; ".join(missing + invalid) or "Select at least one Windy measurement.")
            _refresh_diagnostics(runtime)
            return
        try:
            response = await state["client"].send_observation(payload)
            state.update(status="Upload accepted", last_upload=dt_util.utcnow(), last_http_status=200,
                         last_response=response, last_error="; ".join(missing + invalid) or None,
                         upload_count=state["upload_count"] + 1)
        except (PublisherAuthError, PublisherError) as err:
            state.update(status="Upload failed", last_error=str(err), failure_count=state["failure_count"] + 1)
        _refresh_diagnostics(runtime)

    def weathercloud_payload(values: dict) -> dict:
        payload = {}
        # Weathercloud documents scaled integer units for several fields.
        scale10 = {"temperature": "temp", "dew_point": "dew", "indoor_temperature": "tempin",
                   "humidity": "hum", "indoor_humidity": "humin", "pressure": "bar",
                   "wind_speed": "wspd", "rain_daily": "rain", "rain_rate": "rainrate",
                   "et_daily": "et", "solar_radiation": "solarrad", "uv": "uvi",
                   "noise": "noise", "power_supply": "pwrsply", "station_battery": "battery"}
        for source, target in scale10.items():
            if source in values:
                payload[target] = int(round(values[source] * 10))
        for source, target in (("wind_deg", "wdir"), ("soil_moisture_cb", "soilmoist"),
                               ("leaf_wetness_index", "leafwet"), ("aqi", "aqi"),
                               ("aq_pm25", "pm25"), ("aq_pm10", "pm10"), ("aq_co", "co"),
                               ("aq_no", "no"), ("aq_no2", "no2"), ("aq_so2", "so2"),
                               ("aq_ozone", "o3")):
            if source in values:
                payload[target] = int(round(values[source]))
        return payload

    async def publish_weathercloud(_now=None):
        state = runtime["platforms"].get("weathercloud")
        if state is None:
            return
        values, selected, missing, invalid = await collect("wc", WEATHERCLOUD_FIELDS)
        state.update(last_attempt=dt_util.utcnow(), selected_entities=selected, last_measurement=values, last_http_status=None)
        payload = weathercloud_payload(values)
        if not payload:
            state.update(status="No valid measurements", last_error="; ".join(missing + invalid) or "Select at least one Weathercloud measurement.")
            _refresh_diagnostics(runtime)
            return
        try:
            response = await state["client"].send_observation(payload)
            state.update(status="Upload successful", last_upload=dt_util.utcnow(), last_http_status=200,
                         last_response=response, last_error="; ".join(missing + invalid) or None,
                         upload_count=state["upload_count"] + 1)
        except (PublisherAuthError, PublisherError) as err:
            state.update(status="Upload failed", last_error=str(err), failure_count=state["failure_count"] + 1)
        _refresh_diagnostics(runtime)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    callbacks = []
    if "openweather" in runtime["platforms"]:
        callbacks.append((
            publish_openweather,
            timedelta(minutes=int(config.get(CONF_INTERVAL, 5))),
        ))
    if "weatherunderground" in runtime["platforms"]:
        callbacks.append((
            publish_weather_underground,
            timedelta(minutes=int(config.get(CONF_WU_INTERVAL, 5))),
        ))

    if "windy" in runtime["platforms"]:
        callbacks.append((publish_windy, timedelta(minutes=max(5, int(config.get(CONF_WINDY_INTERVAL, 5))))))
    if "weathercloud" in runtime["platforms"]:
        callbacks.append((publish_weathercloud, timedelta(minutes=int(config.get(CONF_WC_INTERVAL, 10)))))

    # Run only after sensor entities have been added to Home Assistant.
    for publish_callback, interval in callbacks:
        await publish_callback()
        entry.async_on_unload(
            async_track_time_interval(hass, publish_callback, interval)
        )

    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


async def _async_options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload after platform credentials, mappings, or intervals change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload all diagnostic entities and publishing jobs."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return unload_ok
