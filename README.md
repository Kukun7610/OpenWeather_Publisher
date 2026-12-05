<p align="center"><img src="logo.png" alt="OpenWeather Publisher logo" width="180"></p>
<h1 align="center">OpenWeather Publisher</h1>
<p align="center">Publish selected Home Assistant weather-station measurements to OpenWeather Weather Stations API 3.0.</p>

[![HACS](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz/)
[![Version](https://img.shields.io/badge/version-1.4.1-blue.svg)](https://github.com/Kukun7610/OpenWeather_Publisher/releases)

## What's new in 1.4.1

- Fixed entity lookup to accept current and legacy temperature/humidity mapping keys.
- Uses the configured JK-BMS ambient temperature and humidity entities as defaults for new setup.
- Adds actionable diagnostics when no entities are configured or selected entities are missing, unavailable, or non-numeric.
- Adds safe source-entity diagnostics to Home Assistant logs; API keys are never logged.

## What's new in 1.4.0

- Renamed the Home Assistant integration domain and package folder from `mbcap_openweather` to `openweather_publisher`. The displayed name remains **OpenWeather Publisher**.
- Updated HACS metadata and installation paths to use the new domain.

## What's new in 1.3.0

- Measurement uploads explicitly send a top-level JSON array (`[measurement]`), matching the API format verified by a successful HTTP 204 upload test.
- More useful API error details, including HTTP status and a safely truncated response body. API keys are never included in log messages.
- Upload status and last-upload diagnostics now refresh immediately after each attempt.
- Upload status attributes include last attempt, last HTTP status, last measurement values, selected source entities, and success/failure counters.
- Station-list parsing supports OpenWeather's wrapped `{"value": [...], "Count": n}` response.
- Failed uploads are retried automatically at the next configured interval.

## Overview

OpenWeather Publisher maps Home Assistant sensor entities to supported OpenWeather Weather Stations API 3.0 measurement fields. Each field is optional: select only the sensors available at your station. Unselected, unavailable, or invalid values are omitted; a request is skipped if no valid measurement fields remain.

## Supported measurement fields

| API field | Description | Required unit |
|---|---|---|
| `temperature` | Air temperature | °C |
| `humidity` | Relative humidity | % |
| `wind_speed` | Wind speed | m/s |
| `wind_gust` | Maximum wind gust | m/s |
| `wind_deg` | Wind direction | Degrees (0–360) |
| `pressure` | Atmospheric pressure | hPa |
| `rain_1h`, `rain_6h`, `rain_24h` | Rainfall accumulations | mm |
| `snow_1h`, `snow_6h`, `snow_24h` | Snowfall accumulations | mm |
| `dew_point` | Dew point | °C |
| `humidex` | Humidex | °C |
| `heat_index` | Heat index | °C |
| `visibility_distance` | Visibility distance | km |

UV index, solar radiation, sunshine duration, sunrise and sunset are not included as station measurement fields because they are not supported scalar fields in the Weather Stations measurement schema used by this integration. They may be available from other OpenWeather products, but those products are separate from station data ingestion.

## Features

- Individual Home Assistant entity selector for every supported field.
- All sensor mappings optional; configure only hardware you own.
- Change mappings later from **Settings → Devices & services → OpenWeather Publisher → Configure**.
- Publishing interval configurable from 1 to 1,440 minutes (default: 1 minute).
- Numeric validation and omission of unavailable/invalid sensors.
- Diagnostic entities: Upload status, Last successful upload, and Station ID.
- Upload status attributes expose the last API status, error, attempted values, selected entities and upload counters.
- Immediate first upload on integration setup, then periodic uploads.

## Requirements

- Home Assistant 2024.1.0 or newer.
- OpenWeather account with Weather Stations API 3.0 access.
- Station coordinates and altitude.
- Numeric Home Assistant sensor entities using the units listed above. The integration sends numeric values as-is and does not convert units.

## HACS installation

1. Open **HACS → Integrations → ⋮ → Custom repositories**.
2. Add `https://github.com/Kukun7610/OpenWeather_Publisher` and choose **Integration**.
3. Install **OpenWeather Publisher** and restart Home Assistant.
4. Add it under **Settings → Devices & services → Add integration**.

## Upgrade from 1.3.0 (domain rename)

Version 1.4.0 changes the internal Home Assistant domain from `mbcap_openweather` to `openweather_publisher`. Home Assistant treats these as different integrations; it does not automatically transfer config entries between domains.

Before upgrading, record your API key, station name, coordinates, altitude, selected sensor entities, and publishing interval. Keep your existing station ID: the setup flow should find the station by its external ID when you use the same station name.

1. Back up the existing `custom_components/mbcap_openweather` folder and your Home Assistant configuration.
2. Install the new folder `custom_components/openweather_publisher` from this release.
3. Restart Home Assistant.
4. Add **OpenWeather Publisher** again under **Settings → Devices & services → Add integration**. Enter your existing station name and location details, then select your sensors. Use the same station name so the integration can look up the already registered station.
5. Confirm the new integration reports a successful upload.
6. Only after confirming it works, remove the old **MB-CAP OpenWeather** config entry and its old `custom_components/mbcap_openweather` folder.

Because the domain changed, existing config entries, options, and entity registry identifiers are not automatically migrated. You may see new diagnostic entity IDs. Do not delete the old integration until the new one has successfully uploaded.

## Troubleshooting

- **Upload status: Online - upload successful:** OpenWeather accepted the POST request.
- **HTTP 400:** inspect `last_error`; the response body should explain the invalid field or payload.
- **HTTP 401/403:** check the API key and Weather Stations API entitlement.
- **No valid measurements:** select at least one available numeric sensor.
- **Values rejected or incorrect:** verify units; wind speed must be m/s, pressure hPa, temperature °C, rainfall/snowfall mm.
- **No new records visible:** check the successful-upload timestamp and the OpenWeather measurement query time range.

The upload-status entity exposes `last_error`, `last_http_status`, `last_attempt`, `last_measurement`, `selected_entities`, `successful_uploads`, and `failed_uploads` as attributes.

## Security

Enter the API key only in Home Assistant. Never commit it to GitHub, paste it into chat, or include it in screenshots/logs. Revoke and replace any key that has been exposed.

## Repository layout

```text
hacs.json
README.md
logo.png
custom_components/openweather_publisher/
  __init__.py  api.py  config_flow.py  const.py  manifest.json  sensor.py
  brand/icon.png  brand/logo.png
  translations/en.json
```

## References

- [OpenWeather Weather Stations API 3.0](https://openweathermap.org/api/stations)
- [Home Assistant custom integrations](https://developers.home-assistant.io/docs/creating_integration_manifest/)

Community integration; not affiliated with OpenWeather or Home Assistant.
