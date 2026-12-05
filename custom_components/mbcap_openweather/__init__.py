"""Publish selected Home Assistant sensors to OpenWeather Weather Stations API."""
from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from .api import OpenWeatherAuthError, OpenWeatherClient, OpenWeatherError
from .const import CONF_API_KEY, CONF_INTERVAL, CONF_STATION_ID, DOMAIN, PLATFORMS, SENSOR_FIELDS

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up publisher and start periodic uploads."""
    client = OpenWeatherClient(async_get_clientsession(hass), entry.data[CONF_API_KEY])
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
        "client": client,
        "status": "Waiting for first upload",
        "last_upload": None,
        "last_error": None,
    }

    async def publish(_now=None):
        runtime = hass.data[DOMAIN][entry.entry_id]
        config = {**entry.data, **entry.options}
        # Preserve entity selections made by earlier 1.1.0 releases.
        if "temperature" not in config and config.get("temperature_entity"):
            config["temperature"] = config["temperature_entity"]
        if "humidity" not in config and config.get("humidity_entity"):
            config["humidity"] = config["humidity_entity"]

        measurement = {"station_id": entry.data[CONF_STATION_ID], "dt": int(dt_util.utcnow().timestamp())}
        selected, missing, invalid = {}, [], []
        for field, (label, _device_class, _unit) in SENSOR_FIELDS.items():
            entity_id = config.get(field)
            if not entity_id:
                continue
            selected[field] = entity_id
            state = hass.states.get(entity_id)
            if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                missing.append(f"{label}: unavailable")
                continue
            try:
                value = float(state.state)
                if field == "humidity" and not 0 <= value <= 100:
                    raise ValueError("humidity must be between 0 and 100%")
                if field == "wind_deg" and not 0 <= value <= 360:
                    raise ValueError("wind direction must be between 0 and 360 degrees")
                if field == "pressure" and value <= 0:
                    raise ValueError("pressure must be greater than zero")
                if field in ("wind_speed", "wind_gust", "rain_1h", "rain_6h", "rain_24h", "snow_1h", "snow_6h", "snow_24h", "visibility_distance") and value < 0:
                    raise ValueError(f"{label} cannot be negative")
                measurement[field] = round(value, 2)
            except (ValueError, TypeError):
                invalid.append(label)

        runtime.update(selected_entities=selected)
        if len(measurement) == 2:
            runtime.update(status="No valid measurements", last_error="Select at least one supported sensor with a numeric state")
            return
        try:
            await client.send_measurement(measurement)
            errors = []
            if missing:
                errors.append("Unavailable: " + ", ".join(missing))
            if invalid:
                errors.append("Invalid: " + ", ".join(invalid))
            runtime.update(status="Online", last_upload=dt_util.utcnow(), last_error="; ".join(errors) or None)
            _LOGGER.debug("Published %s measurement field(s) to OpenWeather station", len(measurement) - 2)
        except OpenWeatherAuthError as err:
            runtime.update(status="Authentication/API access error", last_error=str(err))
            _LOGGER.error("OpenWeather authentication or API access failed: %s", err)
        except OpenWeatherError as err:
            runtime.update(status="Upload failed; will retry", last_error=str(err))
            _LOGGER.warning("OpenWeather upload failed; will retry at next interval: %s", err)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await publish()
    config = {**entry.data, **entry.options}
    interval = timedelta(minutes=int(config.get(CONF_INTERVAL, 1)))
    entry.async_on_unload(async_track_time_interval(hass, publish, interval))
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


async def _async_options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload integration when options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload publisher."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return unload_ok
