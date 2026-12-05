"""Publish selected Home Assistant sensors to OpenWeather."""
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
from .const import (
    CONF_API_KEY, CONF_INTERVAL, CONF_STATION_ID, DOMAIN, PLATFORMS, SENSOR_FIELDS,
)

_LOGGER = logging.getLogger(__name__)


def _refresh_diagnostics(runtime: dict) -> None:
    """Push changed diagnostics immediately to Home Assistant entities."""
    for entity in runtime.get("entities", []):
        entity.async_write_ha_state()


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up publisher and start periodic uploads."""
    client = OpenWeatherClient(async_get_clientsession(hass), entry.data[CONF_API_KEY])
    runtime = {
        "client": client,
        "status": "Waiting for first upload",
        "last_upload": None,
        "last_attempt": None,
        "last_error": None,
        "last_http_status": None,
        "last_measurement": {},
        "selected_entities": {},
        "entities": [],
        "upload_count": 0,
        "failure_count": 0,
    }
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = runtime

    async def publish(_now=None):
        config = {**entry.data, **entry.options}
        if "temperature" not in config and config.get("temperature_entity"):
            config["temperature"] = config["temperature_entity"]
        if "humidity" not in config and config.get("humidity_entity"):
            config["humidity"] = config["humidity_entity"]

        measurement = {
            "station_id": entry.data[CONF_STATION_ID],
            "dt": int(dt_util.utcnow().timestamp()),
        }
        selected, missing, invalid = {}, [], []
        for field, (label, _device_class, _unit) in SENSOR_FIELDS.items():
            entity_id = config.get(field)
            if not entity_id:
                continue
            selected[field] = entity_id
            state = hass.states.get(entity_id)
            if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                missing.append(f"{label} ({entity_id}): unavailable")
                continue
            try:
                value = float(state.state)
                if field == "humidity" and not 0 <= value <= 100:
                    raise ValueError("humidity must be between 0 and 100%")
                if field == "wind_deg" and not 0 <= value <= 360:
                    raise ValueError("wind direction must be between 0 and 360 degrees")
                if field == "pressure" and value <= 0:
                    raise ValueError("pressure must be greater than zero")
                if field in (
                    "wind_speed", "wind_gust", "rain_1h", "rain_6h", "rain_24h",
                    "snow_1h", "snow_6h", "snow_24h", "visibility_distance",
                ) and value < 0:
                    raise ValueError(f"{label} cannot be negative")
                measurement[field] = round(value, 2)
            except (ValueError, TypeError):
                invalid.append(f"{label} ({entity_id}): invalid numeric value")

        runtime.update(
            last_attempt=dt_util.utcnow(),
            selected_entities=selected,
            last_measurement={k: v for k, v in measurement.items() if k not in ("station_id", "dt")},
            last_http_status=None,
        )
        if len(measurement) == 2:
            details = []
            if missing:
                details.extend(missing)
            if invalid:
                details.extend(invalid)
            runtime.update(
                status="No valid measurements",
                last_error="; ".join(details) or "Select at least one supported sensor with a numeric state.",
            )
            _refresh_diagnostics(runtime)
            _LOGGER.warning("OpenWeather upload skipped: no valid selected measurements")
            return

        try:
            http_status = await client.send_measurement(measurement)
            notes = missing + invalid
            runtime.update(
                status="Online - upload successful",
                last_upload=dt_util.utcnow(),
                last_error="; ".join(notes) or None,
                last_http_status=http_status,
                upload_count=runtime["upload_count"] + 1,
            )
            _LOGGER.info(
                "OpenWeather upload succeeded (HTTP %s); sent %s measurement field(s)",
                http_status, len(measurement) - 2,
            )
        except OpenWeatherAuthError as err:
            runtime.update(
                status="Authentication/API access error", last_error=str(err),
                failure_count=runtime["failure_count"] + 1,
            )
            _LOGGER.error("OpenWeather upload authentication/access failure: %s", err)
        except OpenWeatherError as err:
            runtime.update(
                status="Upload failed - will retry", last_error=str(err),
                failure_count=runtime["failure_count"] + 1,
            )
            _LOGGER.warning("OpenWeather upload failed; will retry at next interval: %s", err)
        _refresh_diagnostics(runtime)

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
