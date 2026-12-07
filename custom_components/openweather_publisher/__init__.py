"""Publish selected Home Assistant weather sensors to weather networks."""
from __future__ import annotations

import logging
import math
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
    PWSWeatherClient, CWOPClient,
)
from .const import (
    CONF_API_KEY, CONF_INTERVAL, CONF_PLATFORMS, CONF_STATION_ID,
    CONF_WU_INTERVAL, CONF_WU_STATION_ID, CONF_WU_STATION_KEY,
    DOMAIN, PLATFORMS, SENSOR_FIELDS, OPENWEATHER_FIELDS, WEATHER_UNDERGROUND_FIELDS,
    WINDY_FIELDS, WEATHERCLOUD_FIELDS, PWSWEATHER_FIELDS, CWOP_FIELDS,
    CONF_PWS_STATION_ID, CONF_PWS_STATION_KEY, CONF_PWS_INTERVAL,
    CONF_CWOP_STATION_ID, CONF_CWOP_LATITUDE, CONF_CWOP_LONGITUDE, CONF_CWOP_INTERVAL,
    CONF_WINDY_STATION_ID, CONF_WINDY_PASSWORD,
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
        if config.get(CONF_PWS_STATION_ID) and config.get(CONF_PWS_STATION_KEY):
            configured.append("pwsweather")
        if config.get(CONF_CWOP_STATION_ID):
            configured.append("cwop")
    return [
        platform for platform in ("openweather", "weatherunderground", "windy", "weathercloud", "pwsweather", "cwop")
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
    _LOGGER.info("OpenWeather Publisher setup: enabled publishers=%s", enabled or ["none"])

    runtime = {"platforms": {}, "entities": []}
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = runtime

    def _log_collection(provider: str, selected: dict, values: dict, missing: list, invalid: list) -> None:
        """Log an attempt and its sensor-selection outcome without credentials or raw values."""
        _LOGGER.debug(
            "[%s] Sensor collection: selected=%s, valid=%s, missing=%s, invalid=%s",
            provider, sorted(selected), sorted(values), missing, invalid,
        )

    def _log_payload(provider: str, payload: dict) -> None:
        """Log payload structure only; never expose station keys or sensor values."""
        _LOGGER.debug("[%s] Prepared payload fields=%s", provider, sorted(payload))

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

    if "pwsweather" in enabled:
        if not config.get(CONF_PWS_STATION_ID) or not config.get(CONF_PWS_STATION_KEY):
            _LOGGER.error("PWSWeather is enabled but its station ID or upload key is missing.")
        else:
            runtime["platforms"]["pwsweather"] = {
                "client": PWSWeatherClient(session, config[CONF_PWS_STATION_ID], config[CONF_PWS_STATION_KEY]),
                "status": "Waiting for first upload", "last_upload": None, "last_attempt": None,
                "last_error": None, "last_http_status": None, "last_response": None,
                "last_measurement": {}, "selected_entities": {}, "upload_count": 0, "failure_count": 0,
            }

    if "cwop" in enabled:
        runtime["platforms"]["cwop"] = {
            "client": CWOPClient(config[CONF_CWOP_STATION_ID]),
            "status": "Waiting for first upload", "last_upload": None, "last_attempt": None,
            "last_error": None, "last_http_status": None, "last_response": None,
            "last_measurement": {}, "selected_entities": {}, "upload_count": 0, "failure_count": 0,
        }

    async def collect(prefix: str, allowed_fields=None):
        values, selected, missing, invalid = {}, {}, [], []
        if allowed_fields is None:
            allowed_fields = {
                "ow": OPENWEATHER_FIELDS, "wu": WEATHER_UNDERGROUND_FIELDS,
                "windy": WINDY_FIELDS, "wc": WEATHERCLOUD_FIELDS, "pws": PWSWEATHER_FIELDS, "cwop": CWOP_FIELDS,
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
                if not math.isfinite(value):
                    raise ValueError("value must be a finite number")
                # The integration uses canonical metric units. Reject a mapped
                # sensor with a different declared unit instead of silently
                # publishing a plausible but numerically incorrect value.
                expected_units = {
                    "temperature": {"°c", "c", "celsius"},
                    "dew_point": {"°c", "c", "celsius"},
                    "soil_temperature": {"°c", "c", "celsius"},
                    "indoor_temperature": {"°c", "c", "celsius"},
                    "wind_speed": {"m/s", "m s-1"},
                    "wind_gust": {"m/s", "m s-1"},
                    "wind_speed_avg_2m": {"m/s", "m s-1"},
                    "wind_gust_10m": {"m/s", "m s-1"},
                    "pressure": {"hpa", "mbar"},
                    "rain_1h": {"mm"}, "rain_6h": {"mm"}, "rain_24h": {"mm"},
                    "rain_daily": {"mm"}, "rain_rate": {"mm/h", "mm/hr"},
                    "snow_1h": {"mm"}, "snow_6h": {"mm"}, "snow_24h": {"mm"},
                    "visibility_distance": {"km"}, "et_daily": {"mm"},
                    "solar_radiation": {"w/m²", "w/m2"},
                    "humidity": {"%", "percent"}, "indoor_humidity": {"%", "percent"},
                    "soil_moisture": {"%", "percent"}, "leaf_wetness": {"%", "percent"},
                    "aq_pm25": {"µg/m³", "µg/m3", "ug/m³", "ug/m3"},
                    "aq_pm10": {"µg/m³", "µg/m3", "ug/m³", "ug/m3"},
                    "aq_ozone": {"ppb"}, "aq_no": {"ppb"}, "aq_no2": {"ppb"},
                    "aq_so2": {"ppb"}, "aq_co": {"ppm"},
                    "uv": {"index", "uvi"}, "aqi": {"index", "us_aqi"},
                    "noise": {"db", "dba"}, "power_supply": {"v"},
                    "station_battery": {"v"}, "soil_moisture_cb": {"cb", "cbar", "centibar", "centibars"},
                    "leaf_wetness_index": {"index"}, "rain_rate": {"mm/h", "mm/hr"},
                    "wind_deg": {"°", "deg"}, "wind_direction_avg_2m": {"°", "deg"},
                }
                # Weathercloud defines CO in ppb; WU/PWSWeather define it in ppm.
                if field == "aq_co" and prefix == "wc":
                    expected_units["aq_co"] = {"ppb"}
                unit = state.attributes.get("unit_of_measurement")
                if unit is not None and field in expected_units:
                    if str(unit).strip().lower() not in expected_units[field]:
                        raise ValueError(
                            f"expected {', '.join(sorted(expected_units[field]))}; sensor declares {unit}"
                        )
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
        _log_collection("OpenWeather", selected, values, missing, invalid)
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
        _log_payload("OpenWeather", values)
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
            _LOGGER.info("[OpenWeather] Upload accepted (HTTP %s); fields=%s", status, list(values))
        except (OpenWeatherAuthError, OpenWeatherError) as err:
            state.update(
                status="Upload failed", last_error=str(err),
                failure_count=state["failure_count"] + 1,
            )
            _LOGGER.warning("[OpenWeather] Upload failed: %s", err)
        except Exception as err:
            state.update(status="Upload failed", last_error=f"Unexpected error: {err}",
                         failure_count=state["failure_count"] + 1)
            _LOGGER.exception("[OpenWeather] Unexpected publishing error")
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
        _log_collection("Weather Underground", selected, values, missing, invalid)
        state.update(
            last_attempt=dt_util.utcnow(), selected_entities=selected,
            last_measurement=values, last_http_status=None,
        )
        payload = weather_underground_payload(values)
        _log_payload("Weather Underground", payload)
        if not payload:
            state.update(
                status="No valid measurements",
                last_error="; ".join(missing + invalid) or
                "No supported Weather Underground source entities are selected.",
            )
            _LOGGER.warning("[Weather Underground] Upload skipped: no valid measurements; details=%s", state["last_error"])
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
            _LOGGER.info("[Weather Underground] Upload successful; fields=%s", sorted(payload))
            _LOGGER.debug("[Weather Underground] Provider response=%s", str(response)[:300])
        except (PublisherAuthError, PublisherError) as err:
            state.update(
                status="Upload failed", last_error=str(err),
                failure_count=state["failure_count"] + 1,
            )
            _LOGGER.warning("[Weather Underground] Upload failed: %s", err)
        except Exception as err:
            state.update(status="Upload failed", last_error=f"Unexpected error: {err}",
                         failure_count=state["failure_count"] + 1)
            _LOGGER.exception("[Weather Underground] Unexpected publishing error")
        _refresh_diagnostics(runtime)

    async def publish_pwsweather(_now=None):
        state = runtime["platforms"].get("pwsweather")
        if state is None:
            return
        values, selected, missing, invalid = await collect("pws", PWSWEATHER_FIELDS)
        _log_collection("PWSWeather", selected, values, missing, invalid)
        state.update(last_attempt=dt_util.utcnow(), selected_entities=selected, last_measurement=values, last_http_status=None)
        payload = weather_underground_payload(values)
        # PWSWeather's submit API examples use the lower-case `uv` key.
        if "UV" in payload:
            payload["uv"] = payload.pop("UV")
        _log_payload("PWSWeather", payload)
        if not payload:
            state.update(status="No valid measurements", last_error="; ".join(missing + invalid) or "Select at least one PWSWeather measurement.")
            _LOGGER.warning("PWSWeather upload skipped: no valid measurements; details=%s", state["last_error"])
            _refresh_diagnostics(runtime)
            return
        payload["dateutc"] = dt_util.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        try:
            response = await state["client"].send_observation(payload)
            state.update(status="Upload successful", last_upload=dt_util.utcnow(), last_http_status=200,
                         last_response=response, last_error="; ".join(missing + invalid) or None,
                         upload_count=state["upload_count"] + 1)
            _LOGGER.info("[PWSWeather] Upload successful; fields=%s", sorted(payload))
            _LOGGER.debug("[PWSWeather] Provider response=%s", str(response)[:300])
        except (PublisherAuthError, PublisherError) as err:
            state.update(status="Upload failed", last_error=str(err), failure_count=state["failure_count"] + 1)
            _LOGGER.warning("[PWSWeather] Upload failed: %s", err)
        except Exception as err:
            state.update(status="Upload failed", last_error=f"Unexpected error: {err}",
                         failure_count=state["failure_count"] + 1)
            _LOGGER.exception("[PWSWeather] Unexpected publishing error")
        _refresh_diagnostics(runtime)

    def _aprs_coordinate(value: float, latitude: bool) -> str:
        hemisphere = ("N" if value >= 0 else "S") if latitude else ("E" if value >= 0 else "W")
        absolute = abs(value)
        degrees = int(absolute)
        minutes = round((absolute - degrees) * 60, 2)
        if minutes >= 60.0:
            degrees += 1
            minutes = 0.0
        width = 2 if latitude else 3
        if degrees > (90 if latitude else 180):
            raise ValueError("CWOP coordinate is outside the valid range")
        return f"{degrees:0{width}d}{minutes:05.2f}{hemisphere}"

    def _cwop_packet(values: dict) -> str:
        """Build a fixed-width APRS weather packet; unavailable fields use dots."""
        now = dt_util.utcnow()
        lat = float(config[CONF_CWOP_LATITUDE])
        lon = float(config[CONF_CWOP_LONGITUDE])
        packet = f"{config[CONF_CWOP_STATION_ID]}>APRS,TCPIP*:@{now:%d%H%Mz}{_aprs_coordinate(lat, True)}/{_aprs_coordinate(lon, False)}_"

        # APRS weather fields have a fixed order and fixed widths. Dots mark
        # measurements that were not selected or are currently unavailable.
        wind_direction = f"{int(round(values['wind_deg'])) % 360:03d}" if "wind_deg" in values else "..."
        wind_mph = int(round(values["wind_speed"] * 2.2369362921)) if "wind_speed" in values else None
        wind_speed = f"{wind_mph:03d}" if wind_mph is not None and wind_mph <= 999 else "..."
        packet += f"{wind_direction}/{wind_speed}"
        gust_mph = int(round(values["wind_gust"] * 2.2369362921)) if "wind_gust" in values else None
        packet += f"g{gust_mph:03d}" if gust_mph is not None and gust_mph <= 999 else "g..."
        if "temperature" in values:
            temp_f = int(round(values["temperature"] * 9 / 5 + 32))
            if -99 <= temp_f <= 999:
                packet += f"t{temp_f:03d}" if temp_f >= 0 else f"t-{abs(temp_f):02d}"
            else:
                packet += "t..."
        else:
            packet += "t..."

        for source, code in (("rain_1h", "r"), ("rain_24h", "p"), ("rain_daily", "P")):
            if source in values:
                rain_hundredths_in = int(round(values[source] / 25.4 * 100))
                packet += f"{code}{rain_hundredths_in:03d}" if rain_hundredths_in <= 999 else f"{code}..."
            else:
                packet += f"{code}..."

        if "humidity" in values:
            humidity = int(round(values["humidity"]))
            packet += f"h{0 if humidity == 100 else humidity:02d}"
        else:
            packet += "h.."

        # APRS b-field is mean-sea-level pressure (hPa), not raw station pressure.
        if "pressure" in values:
            pressure_tenths = int(round(values["pressure"] * 10))
            packet += f"b{pressure_tenths:05d}" if 0 <= pressure_tenths <= 99999 else "b....."
        else:
            packet += "b....."
        return packet

    async def publish_cwop(_now=None):
        state = runtime["platforms"].get("cwop")
        if state is None:
            return
        values, selected, missing, invalid = await collect("cwop", CWOP_FIELDS)
        _log_collection("CWOP", selected, values, missing, invalid)
        state.update(last_attempt=dt_util.utcnow(), selected_entities=selected, last_measurement=values, last_http_status=None)
        if not values:
            state.update(status="No valid measurements", last_error="; ".join(missing + invalid) or "Select at least one CWOP measurement.")
            _LOGGER.warning("[CWOP] Upload skipped: no valid measurements; details=%s", state["last_error"])
            _refresh_diagnostics(runtime)
            return
        packet = _cwop_packet(values)
        _LOGGER.debug("[CWOP] Prepared APRS weather packet (length=%s; station identifier redacted)", len(packet))
        try:
            response = await state["client"].send_packet(packet)
            state.update(status="Packet transmitted", last_upload=dt_util.utcnow(), last_response=response,
                         last_error="; ".join(missing + invalid) or None, upload_count=state["upload_count"] + 1)
            _LOGGER.info("[CWOP] Packet transmitted (station identifier redacted)", config[CONF_CWOP_STATION_ID])
        except PublisherError as err:
            state.update(status="Transmission failed", last_error=str(err), failure_count=state["failure_count"] + 1)
            _LOGGER.warning("[CWOP] Transmission failed: %s", err)
        except Exception as err:
            state.update(status="Transmission failed", last_error=f"Unexpected error: {err}",
                         failure_count=state["failure_count"] + 1)
            _LOGGER.exception("[CWOP] Unexpected transmission error")
        _refresh_diagnostics(runtime)

    async def publish_windy(_now=None):
        state = runtime["platforms"].get("windy")
        if state is None:
            return
        values, selected, missing, invalid = await collect("windy", WINDY_FIELDS)
        _log_collection("Windy", selected, values, missing, invalid)
        state.update(last_attempt=dt_util.utcnow(), selected_entities=selected, last_measurement=values, last_http_status=None)
        payload = {"ts": int(dt_util.utcnow().timestamp())}
        for source, target in (("temperature", "temp"), ("humidity", "humidity"), ("wind_speed", "wind"),
                               ("wind_deg", "winddir"), ("wind_gust", "gust"), ("dew_point", "dewpoint"),
                               ("uv", "uv"), ("rain_1h", "precip")):
            if source in values:
                payload[target] = values[source]
        # Windy Stations API v2 expects pressure in Pa, not hPa.
        if "pressure" in values:
            payload["pressure"] = int(round(values["pressure"] * 100))
        payload["softwaretype"] = "OpenWeatherPublisher_1.7.2"
        _log_payload("Windy", payload)
        if not any(key != "softwaretype" for key in payload):
            state.update(status="No valid measurements", last_error="; ".join(missing + invalid) or "Select at least one Windy measurement.")
            _LOGGER.warning("[Windy] Upload skipped: no valid measurements; details=%s", state["last_error"])
            _refresh_diagnostics(runtime)
            return
        try:
            response = await state["client"].send_observation(payload)
            state.update(status="Upload accepted", last_upload=dt_util.utcnow(), last_http_status=200,
                         last_response=response, last_error="; ".join(missing + invalid) or None,
                         upload_count=state["upload_count"] + 1)
            _LOGGER.info("[Windy] Upload accepted; fields=%s; response=%s", list(payload), response[:200])
        except (PublisherAuthError, PublisherError) as err:
            state.update(status="Upload failed", last_error=str(err), failure_count=state["failure_count"] + 1)
            _LOGGER.warning("[Windy] Upload failed: %s", err)
        except Exception as err:
            state.update(status="Upload failed", last_error=f"Unexpected error: {err}",
                         failure_count=state["failure_count"] + 1)
            _LOGGER.exception("[Windy] Unexpected publishing error")
        _refresh_diagnostics(runtime)

    def weathercloud_payload(values: dict) -> dict:
        payload = {}
        # Weathercloud documents scaled integer units for several fields.
        scale10 = {"temperature": "temp", "dew_point": "dew", "indoor_temperature": "tempin",
                   "pressure": "bar",
                   "wind_speed": "wspd", "rain_daily": "rain", "rain_rate": "rainrate",
                   "et_daily": "et", "solar_radiation": "solarrad", "uv": "uvi",
                   "noise": "noise", "power_supply": "pwrsply", "station_battery": "battery"}
        for source, target in scale10.items():
            if source in values:
                payload[target] = int(round(values[source] * 10))
        # Weathercloud humidity is a plain 0-100 percentage, unlike its
        # temperature/pressure/wind fields which use documented x10 scaling.
        for source, target in (("humidity", "hum"), ("indoor_humidity", "humin"),
                               ("wind_deg", "wdir"), ("soil_moisture_cb", "soilmoist"),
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
        _log_collection("Weathercloud", selected, values, missing, invalid)
        state.update(last_attempt=dt_util.utcnow(), selected_entities=selected, last_measurement=values, last_http_status=None)
        payload = weathercloud_payload(values)
        _log_payload("Weathercloud", payload)
        if not payload:
            state.update(status="No valid measurements", last_error="; ".join(missing + invalid) or "Select at least one Weathercloud measurement.")
            _LOGGER.warning("[Weathercloud] Upload skipped: no valid measurements; details=%s", state["last_error"])
            _refresh_diagnostics(runtime)
            return
        try:
            response = await state["client"].send_observation(payload)
            state.update(status="Upload successful", last_upload=dt_util.utcnow(), last_http_status=200,
                         last_response=response, last_error="; ".join(missing + invalid) or None,
                         upload_count=state["upload_count"] + 1)
            _LOGGER.info("[Weathercloud] Upload successful; fields=%s; response=%s", list(payload), response)
        except (PublisherAuthError, PublisherError) as err:
            state.update(status="Upload failed", last_error=str(err), failure_count=state["failure_count"] + 1)
            _LOGGER.warning("[Weathercloud] Upload failed: %s", err)
        except Exception as err:
            state.update(status="Upload failed", last_error=f"Unexpected error: {err}",
                         failure_count=state["failure_count"] + 1)
            _LOGGER.exception("[Weathercloud] Unexpected publishing error")
        _refresh_diagnostics(runtime)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    callbacks = []
    if "openweather" in runtime["platforms"]:
        callbacks.append(("OpenWeather", publish_openweather, timedelta(minutes=int(config.get(CONF_INTERVAL, 5)))))
    if "weatherunderground" in runtime["platforms"]:
        callbacks.append(("Weather Underground", publish_weather_underground, timedelta(minutes=int(config.get(CONF_WU_INTERVAL, 5)))))
    if "windy" in runtime["platforms"]:
        callbacks.append(("Windy", publish_windy, timedelta(minutes=max(5, int(config.get(CONF_WINDY_INTERVAL, 5))))))
    if "weathercloud" in runtime["platforms"]:
        callbacks.append(("Weathercloud", publish_weathercloud, timedelta(minutes=max(10, int(config.get(CONF_WC_INTERVAL, 10))))))
    if "pwsweather" in runtime["platforms"]:
        callbacks.append(("PWSWeather", publish_pwsweather, timedelta(minutes=int(config.get(CONF_PWS_INTERVAL, 5)))))
    if "cwop" in runtime["platforms"]:
        callbacks.append(("CWOP", publish_cwop, timedelta(minutes=max(5, int(config.get(CONF_CWOP_INTERVAL, 5))))))

    # Isolate every publisher. A malformed sensor or unexpected exception in
    # one destination must never prevent the remaining destinations from running.
    def _make_safe_callback(provider_name, publish_callback):
        async def _safe_callback(now=None):
            _LOGGER.info("[%s] Publishing attempt started", provider_name)
            try:
                await publish_callback(now)
            except Exception as err:
                state = runtime["platforms"].get(provider_name.lower().replace(" ", ""))
                # Platform keys differ for Weather Underground; resolve explicitly.
                if state is None:
                    key = {"Weather Underground": "weatherunderground"}.get(provider_name, provider_name.lower())
                    state = runtime["platforms"].get(key)
                if state is not None:
                    state.update(status="Unexpected publishing error", last_error=str(err),
                                 failure_count=state.get("failure_count", 0) + 1)
                _LOGGER.exception("[%s] Unhandled publisher exception; other publishers remain scheduled", provider_name)
                _refresh_diagnostics(runtime)
        return _safe_callback

    # Run only after sensor entities have been added to Home Assistant.
    for provider_name, publish_callback, interval in callbacks:
        safe_callback = _make_safe_callback(provider_name, publish_callback)
        _LOGGER.info("[%s] Scheduler registered; interval=%s", provider_name, interval)
        await safe_callback()
        entry.async_on_unload(async_track_time_interval(hass, safe_callback, interval))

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
