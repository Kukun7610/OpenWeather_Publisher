<p align="center"><img src="logo.png" alt="OpenWeather Publisher logo" width="180"></p>
<h1 align="center">OpenWeather Publisher</h1>
<p align="center">Publish Home Assistant weather-station measurements to OpenWeather Weather Stations API 3.0.</p>

[![HACS](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz/)
[![Version](https://img.shields.io/badge/version-1.2.0-blue.svg)](https://github.com/Kukun7610/OpenWeather_Publisher/releases)

## Overview

OpenWeather Publisher lets you map your own Home Assistant sensor entities to the measurement fields accepted by OpenWeather Weather Stations API 3.0. Every field is optional. Choose only the sensors/instruments installed at your station; unselected or unavailable entities are omitted from each upload.

## Supported measurement fields

| OpenWeather API field | Description | Required unit |
|---|---|---|
| `temperature` | Air temperature | °C |
| `humidity` | Relative humidity | % |
| `wind_speed` | Wind speed | m/s |
| `wind_gust` | Maximum wind gust | m/s |
| `wind_deg` | Wind direction | Degrees, 0–360 |
| `pressure` | Atmospheric pressure | hPa |
| `rain_1h`, `rain_6h`, `rain_24h` | Rainfall accumulations | mm |
| `snow_1h`, `snow_6h`, `snow_24h` | Snowfall accumulations | mm |
| `dew_point` | Dew point | °C |
| `humidex` | Humidex | °C |
| `heat_index` | Heat index | °C |
| `visibility_distance` | Visibility distance | km |

### UV index, solar radiation and other weather values

**UV index is not currently an accepted measurement field in the published Weather Stations API 3.0 schema.** The same applies to solar radiation, sunshine duration, sunrise and sunset. OpenWeather documents UV index in other products such as One Call API, but those fields cannot be assumed to be accepted by the separate personal-station `/measurements` endpoint. This integration intentionally does not send unsupported keys, because doing so can cause an upload to be rejected.

The station API also documents structured `clouds[]` and `weather[]` METAR-style arrays (cloud amount/base height/type and weather descriptors). These are not simple scalar sensor fields, so this version's entity picker focuses on the documented scalar measurements listed above. UV/cloud/METAR support can be added if OpenWeather publishes a compatible ingestion schema and mapping behavior is implemented.

## Features

- Independent Home Assistant entity dropdown for every supported scalar measurement.
- All measurement mappings are optional; you do not need every sensor type.
- Change selected sensors later using the integration's **Configure** options.
- Publishing interval from 1 to 1,440 minutes; default is 1 minute.
- Numeric state validation and omission of unselected/unavailable entities.
- Diagnostic entities for upload status, last successful upload and station ID.
- API key is stored in the Home Assistant config entry, not in source code.

## Requirements

- Home Assistant 2024.1.0 or newer.
- OpenWeather account with **Weather Stations API 3.0** access enabled. A regular weather API key may not include this entitlement.
- Station latitude, longitude and altitude.
- Home Assistant sensor entities for the measurements you want to publish.

## HACS installation

1. Open **HACS → Integrations**.
2. Open the three-dot menu and choose **Custom repositories**.
3. Add `https://github.com/Kukun7610/OpenWeather_Publisher` and select **Integration**.
4. Find **OpenWeather Publisher** and install it.
5. Restart Home Assistant.
6. Go to **Settings → Devices & services → Add integration** and search for **OpenWeather Publisher**.

## Configuration

1. Enter your OpenWeather API key and station details.
2. Choose a Home Assistant entity for each measurement you want to upload. Leave unused fields blank.
3. Set the publishing interval.
4. Submit the form. The integration registers or reuses the station using its external ID, then starts publishing.

To change sensor mappings later, open **Settings → Devices & services → OpenWeather Publisher → Configure**. Choose the new entities and save; the integration reloads with the updated mappings.

### Units are important

The entity's numeric state is sent as-is; this integration does **not** automatically convert units. Select entities reporting the units in the table above. For example, wind speed must be m/s (not km/h), pressure must be hPa, and temperature must be °C. Rain/snow fields must represent the matching accumulation window in mm.

## Security

Enter the API key only in Home Assistant. Never commit it to GitHub or paste it into issue reports or chat. Protect Home Assistant configuration files and backups because they contain integration credentials. If a key has been exposed, revoke it in your OpenWeather account and create a replacement.

## Troubleshooting

- **Authentication/API access error:** verify the API key and confirm Weather Stations API 3.0 access is enabled.
- **No valid measurements:** select at least one supported sensor with a numeric state.
- **A reading is missing:** check that the entity exists, is available and has a numeric state.
- **Values look wrong:** confirm the entity's unit matches the required unit; automatic conversion is not performed.
- **Upload failed:** inspect the Upload status entity and its `last_error` attribute.

## Upgrade notes

Version **1.2.0** retains the internal integration domain `mbcap_openweather`. This is intentional: existing 1.1.0 installations can upgrade without deleting and re-adding their integration entry. Existing temperature and humidity mappings are retained and new measurement selectors are available in Configure options.

## Repository layout

```text
hacs.json
logo.png
custom_components/mbcap_openweather/
  __init__.py  api.py  config_flow.py  const.py  manifest.json  sensor.py
  brand/icon.png  brand/logo.png
  translations/en.json
```

## References

- [OpenWeather Weather Stations API 3.0](https://openweathermap.org/api/stations) — station registration and supported station-measurement fields.
- [OpenWeather One Call API](https://openweathermap.org/api/one-call-api) — separate weather API product that documents UV index and other weather data.

Community integration; not affiliated with OpenWeather or Home Assistant.
