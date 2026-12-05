# MB-CAP OpenWeather Publisher for Home Assistant

A custom Home Assistant integration that publishes two existing HA sensor entities to OpenWeather Weather Stations API 3.0:

- Temperature: `sensor.ambient_temperature` (°C)
- Relative humidity: `sensor.ambient_humidity` (%)
- Default interval: every 1 minute
- Default station name: `MB-CAP Weather Station`

It registers the station during the config flow, reuses an existing station with the same generated external ID if found, and stores the returned station ID in the Home Assistant config entry. The API key is stored in the config entry and is never written to logs.

## Requirements

1. A Home Assistant installation with custom integrations enabled.
2. An OpenWeather account and an API key with **Weather Stations API 3.0** access. A normal Current Weather API key may not have this entitlement; confirm/enable Weather Stations API access in your OpenWeather account.
3. Latitude, longitude and altitude for the physical station.
4. The two source entities must exist and report numeric values. Temperature must be Celsius; humidity must be percent.

## Install

1. Copy the `custom_components/mbcap_openweather` folder into `<HA config>/custom_components/`.
2. Restart Home Assistant.
3. Open **Settings → Devices & services → Add integration**.
4. Search for **MB-CAP OpenWeather Publisher**.
5. Enter your OpenWeather API key, station name (`MB-CAP Weather Station`), exact station coordinates and altitude.
6. Keep the default source entities and 1-minute interval, or change them in the form.

The API key is entered directly into Home Assistant's setup form. Do not paste it into chat, YAML shared publicly, screenshots, or logs. Home Assistant stores it in its local config-entry storage. Protect access to your Home Assistant configuration and backups.

## What it sends

The integration sends a JSON measurement array to `https://api.openweathermap.org/data/3.0/measurements` with `station_id`, Unix timestamp `dt`, `temperature`, and `humidity`. It sends an initial reading after setup and then repeats at the configured interval. Failed uploads are retried on the next interval.

## Entities

The integration creates diagnostic entities for upload status, last successful upload timestamp, and OpenWeather station ID. The upload status entity exposes a `last_error` attribute when an upload fails.

## Troubleshooting

- **Invalid key / API access:** OpenWeather Weather Stations API access is separate from merely having a regular weather API key. Confirm the account has access to Weather Stations API 3.0.
- **No station ID:** Check API access and retry setup. The integration checks the station list for the generated external ID before creating a station to reduce duplicate registration.
- **Waiting for source entities:** Confirm the entity IDs are exactly `sensor.ambient_temperature` and `sensor.ambient_humidity` (or change them during setup).
- **Invalid sensor data:** Temperature must be numeric and in Celsius; humidity must be numeric from 0 to 100.
- **No recent upload:** Check the integration's Upload status and `last_error` attribute. It retries at the next scheduled minute.

## API notes

OpenWeather's documentation describes `POST /stations` for station registration and `POST /measurements` for observation uploads. The API key is passed as the `appid` query parameter. Measurements return HTTP 204 on successful dispatch. See https://openweathermap.org/api/stations.

This is a community custom integration, not an official Home Assistant or OpenWeather product. It has not been tested against the user's OpenWeather account; API access must be confirmed during setup.
