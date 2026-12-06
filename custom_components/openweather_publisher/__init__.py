"""Publish selected Home Assistant sensors to weather platforms."""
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
    PublisherAuthError, PublisherError, WeatherUndergroundClient,
)
from .const import (
    CONF_API_KEY, CONF_INTERVAL, CONF_PLATFORMS, CONF_STATION_ID,
    CONF_WU_INTERVAL, CONF_WU_STATION_ID, CONF_WU_STATION_KEY,
    DOMAIN, PLATFORMS, SENSOR_FIELDS,
)

_LOGGER = logging.getLogger(__name__)


def _refresh_diagnostics(runtime: dict) -> None:
    for entity in runtime.get("entities", []):
        entity.async_write_ha_state()


def _selected_entity(config: dict, prefix: str, field: str):
    # Backward compatibility with v1.4.x OpenWeather entity keys.
    keys = [f"{prefix}_{field}"]
    if prefix == "ow":
        keys.extend((field, "temperature_entity" if field == "temperature" else "humidity_entity" if field == "humidity" else ""))
    for key in keys:
        if key and isinstance(config.get(key), str) and config[key].strip():
            return config[key].strip()
    return None


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate existing v1.4.x entries without losing OpenWeather settings."""
    if entry.version == 1:
        migrated = dict(entry.data)
        migrated.setdefault(CONF_PLATFORMS, ["openweather"])
        for field in SENSOR_FIELDS:
            if migrated.get(field):
                migrated.setdefault(f"ow_{field}", migrated[field])
        hass.config_entries.async_update_entry(
            entry, data=migrated, version=2
        )
        _LOGGER.info("Migrated OpenWeather Publisher configuration to v1.5 format")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up independent publishing engines for selected platforms."""
    session = async_get_clientsession(hass)
    config = {**entry.data, **entry.options}
    enabled = config.get(CONF_PLATFORMS)
    if enabled is None:
        enabled = ["openweather"] if config.get(CONF_API_KEY) else []
        if config.get(CONF_WU_STATION_ID) and config.get(CONF_WU_STATION_KEY):
            enabled.append("weatherunderground")

    runtime = {
        "platforms": {},
        "entities": [],
    }
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = runtime

    async def collect(prefix: str):
        values, selected, missing, invalid = {}, {}, [], []
        for field, (label, _device_class, _unit) in SENSOR_FIELDS.items():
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
                    raise ValueError("humidity must be between 0 and 100")
                if field == "wind_deg" and not 0 <= value <= 360:
                    raise ValueError("wind direction must be between 0 and 360")
                if field == "pressure" and value <= 0:
                    raise ValueError("pressure must be positive")
                if field in ("wind_speed", "wind_gust", "rain_1h", "rain_6h",
                             "rain_24h", "snow_1h", "snow_6h", "snow_24h",
                             "visibility_distance") and value < 0:
                    raise ValueError(f"{label} cannot be negative")
                values[field] = round(value, 2)
            except (ValueError, TypeError) as err:
                invalid.append(f"{label} ({entity_id}): invalid value ({err})")
        return values, selected, missing, invalid

    async def publish_openweather(_now=None):
        state = runtime["platforms"]["openweather"]
        values, selected, missing, invalid = await collect("ow")
        state.update(last_attempt=dt_util.utcnow(), selected_entities=selected,
                     last_measurement=values, last_http_status=None)
        if not values:
            state.update(status="No valid measurements",
                         last_error="; ".join(missing + invalid) or "Select at least one OpenWeather sensor.")
            _refresh_diagnostics(runtime)
            _LOGGER.warning("OpenWeather upload skipped: no valid OpenWeather sensor measurements.")
            return
        measurement = {
            "station_id": config[CONF_STATION_ID],
            "dt": int(dt_util.utcnow().timestamp()),
            **values,
        }
        try:
            status = await state["client"].send_measurement(measurement)
            state.update(status="Upload accepted", last_upload=dt_util.utcnow(),
                         last_http_status=status, last_error="; ".join(missing + invalid) or None,
                         upload_count=state["upload_count"] + 1)
            _LOGGER.info("OpenWeather upload accepted (HTTP %s); fields=%s", status, list(values))
        except (OpenWeatherAuthError, OpenWeatherError) as err:
            state.update(status="Upload failed", last_error=str(err),
                         failure_count=state["failure_count"] + 1)
            _LOGGER.warning("OpenWeather upload failed: %s", err)
        _refresh_diagnostics(runtime)

    def _wu_payload(values: dict):
        """Convert normalized SI/metric values to Weather Underground units."""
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
        return payload

    async def publish_weather_underground(_now=None):
        state = runtime["platforms"]["weatherunderground"]
        values, selected, missing, invalid = await collect("wu")
        state.update(last_attempt=dt_util.utcnow(), selected_entities=selected,
                     last_measurement=values, last_http_status=None)
        payload = _wu_payload(values)
        if not payload:
            state.update(status="No supported valid measurements",
                         last_error="; ".join(missing + invalid) or "Select at least one supported Weather Underground sensor.")
            _refresh_diagnostics(runtime)
            _LOGGER.warning("Weather Underground upload skipped: no supported sensor measurements.")
            return
        payload["dateutc"] = dt_util.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        try:
            response = await state["client"].send_observation(payload)
            state.update(status="Upload successful", last_upload=dt_util.utcnow(),
                         last_http_status=200, last_response=response,
                         last_error="; ".join(missing + invalid) or None,
                         upload_count=state["upload_count"] + 1)
            _LOGGER.info("Weather Underground upload successful; fields=%s", list(payload))
        except (PublisherAuthError, PublisherError) as err:
            state.update(status="Upload failed", last_error=str(err),
                         failure_count=state["failure_count"] + 1)
            _LOGGER.warning("Weather Underground upload failed: %s", err)
        _refresh_diagnostics(runtime)

    callbacks = []
    if "openweather" in enabled and config.get(CONF_API_KEY) and config.get(CONF_STATION_ID):
        runtime["platforms"]["openweather"] = {
            "client": OpenWeatherClient(session, config[CONF_API_KEY]),
            "status": "Waiting for first upload", "last_upload": None,
            "last_attempt": None, "last_error": None, "last_http_status": None,
            "last_measurement": {}, "selected_entities": {},
            "upload_count": 0, "failure_count": 0,
        }
        callbacks.append((
            publish_openweather,
            timedelta(minutes=int(config.get(CONF_INTERVAL, 5))),
        ))

    if ("weatherunderground" in enabled and config.get(CONF_WU_STATION_ID)
            and config.get(CONF_WU_STATION_KEY)):
        runtime["platforms"]["weatherunderground"] = {
            "client": WeatherUndergroundClient(
                session, config[CONF_WU_STATION_ID], config[CONF_WU_STATION_KEY]
            ),
            "status": "Waiting for first upload", "last_upload": None,
            "last_attempt": None, "last_error": None, "last_http_status": None,
            "last_response": None, "last_measurement": {}, "selected_entities": {},
            "upload_count": 0, "failure_count": 0,
        }
        callbacks.append((
            publish_weather_underground,
            timedelta(minutes=int(config.get(CONF_WU_INTERVAL, 5))),
        ))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    for callback_fn, interval in callbacks:
        await callback_fn()
        entry.async_on_unload(async_track_time_interval(hass, callback_fn, interval))

    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


async def _async_options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return unload_ok
