"""Publish Home Assistant sensor readings to OpenWeather Weather Stations API."""
from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from .api import OpenWeatherAuthError, OpenWeatherClient, OpenWeatherError
from .const import (
    CONF_API_KEY, CONF_HUMIDITY_ENTITY, CONF_INTERVAL, CONF_STATION_ID,
    CONF_TEMP_ENTITY, DOMAIN, PLATFORMS,
)

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up publisher and start periodic uploads."""
    session = async_get_clientsession(hass)
    client = OpenWeatherClient(session, entry.data[CONF_API_KEY])
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
        "client": client,
        "status": "Waiting for first upload",
        "last_upload": None,
        "last_error": None,
    }

    async def publish(_now=None):
        runtime = hass.data[DOMAIN][entry.entry_id]
        temp_state = hass.states.get(entry.data[CONF_TEMP_ENTITY])
        humidity_state = hass.states.get(entry.data[CONF_HUMIDITY_ENTITY])
        if temp_state is None or humidity_state is None:
            runtime.update(status="Waiting for source entities", last_error="One or both source entities were not found")
            return
        if temp_state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE) or humidity_state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            runtime.update(status="Waiting for valid sensor readings", last_error="A source entity is unavailable")
            return
        try:
            temperature = float(temp_state.state)
            humidity = float(humidity_state.state)
            if not (-100 <= temperature <= 70) or not (0 <= humidity <= 100):
                raise ValueError("Sensor value is outside a plausible range")
            measurement = {
                "station_id": entry.data[CONF_STATION_ID],
                "dt": int(dt_util.utcnow().timestamp()),
                "temperature": round(temperature, 2),
                "humidity": round(humidity, 2),
            }
            await client.send_measurement(measurement)
            runtime.update(status="Online", last_upload=dt_util.utcnow(), last_error=None)
            _LOGGER.debug("Published temperature and humidity to OpenWeather station")
        except (ValueError, TypeError) as err:
            runtime.update(status="Invalid sensor data", last_error=str(err))
            _LOGGER.warning("Could not publish sensor values: %s", err)
        except OpenWeatherAuthError as err:
            runtime.update(status="Authentication/API access error", last_error=str(err))
            _LOGGER.error("OpenWeather authentication or API access failed: %s", err)
        except OpenWeatherError as err:
            runtime.update(status="Upload failed; will retry", last_error=str(err))
            _LOGGER.warning("OpenWeather upload failed; will retry at next interval: %s", err)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # Send an initial observation and then repeat at the configured interval.
    await publish()
    interval = timedelta(minutes=int(entry.data[CONF_INTERVAL]))
    cancel = async_track_time_interval(hass, publish, interval)
    entry.async_on_unload(cancel)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload publisher."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return unload_ok
