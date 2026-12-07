<p align="center">
  <img src="logo.png" alt="OpenWeather Publisher logo" width="160">
</p>

<h1 align="center">OpenWeather Publisher</h1>
<p align="center">A multi-platform weather-station publisher for Home Assistant.</p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/config_flow_start/?domain=openweather_publisher"><img src="https://my.home-assistant.io/badges/config_flow_start.svg" alt="Open your Home Assistant instance and start setting up OpenWeather Publisher."></a>
</p>

<p align="center">
  <a href="https://hacs.xyz/"><img src="https://img.shields.io/badge/HACS-Custom-orange.svg" alt="HACS"></a>
  <img src="https://img.shields.io/badge/version-1.7.2-blue.svg" alt="Version 1.7.2">
  <img src="https://img.shields.io/badge/Home%20Assistant-custom%20integration-41BDF5.svg" alt="Home Assistant integration">
</p>

OpenWeather Publisher connects the weather sensors already available in Home Assistant to external weather-station networks. It supports six publishing destinations:

- [OpenWeather Weather Stations API 3.0](https://openweathermap.org/stations)
- [Weather Underground Personal Weather Station (PWS)](https://www.wunderground.com/)
- [Windy Stations](https://stations.windy.com/)
- [Weathercloud](https://weathercloud.net/)
- [PWSWeather](https://www.pwsweather.com/)
- [CWOP](https://wxqa.com/)

It works with sensors provided by ESPHome, ESP32/ESP8266 projects, DIY weather stations, and other Home Assistant integrations. No special firmware is required: the integration reads selected Home Assistant sensor entities and prepares a separate upload for each configured destination.

> **Version 1.7.2:** Adds consistent publisher logging, safe scheduler isolation, and clarified Weathercloud electrical telemetry. Includes the six publishers introduced in v1.7.1. All destinations are configured as separate integration entries with independent credentials or station identity, sensor mappings, publishing intervals, and diagnostics.

---

## Contents

- [Features](#features)
- [How the integration is organised](#how-the-integration-is-organised)
- [Platform overview](#platform-overview)
- [Installation](#installation)
- [Initial setup](#initial-setup)
- [Configure or change sensor mappings](#configure-or-change-sensor-mappings)
- [Supported measurements](#supported-measurements)
- [Publishing intervals](#publishing-intervals)
- [Diagnostics](#diagnostics)
- [Troubleshooting](#troubleshooting)
- [Security and privacy](#security-and-privacy)
- [Requirements](#requirements)
- [Contributing](#contributing)
- [License](#license)

## Features

- **Six publishing destinations** – OpenWeather, Weather Underground, Windy Stations, Weathercloud, PWSWeather, and CWOP.
- **Independent sensor mappings** – Select a different Home Assistant entity for the same measurement on each platform.
- **Independent credentials** – Each destination stores its own station/device credentials.
- **Independent schedules** – Each publisher has its own upload interval.
- **Guided setup** – Choose a platform, enter its connection details, then select the measurements to publish.
- **Optional measurements** – Only selected, available, valid numeric sensor values are included in an upload.
- **Measurement validation** – Checks numeric values and selected measurement ranges before publishing.
- **Unit conversion and payload formatting** – Converts supported readings to the destination's expected representation.
- **Platform-specific diagnostics** – Exposes upload status and last successful upload for each configured destination.
- **Legacy OpenWeather compatibility** – Existing v1.4.1 OpenWeather configuration entries are migrated to the newer entry format while retaining their existing sensor selections.

## How the integration is organised

Each destination is added as a **separate OpenWeather Publisher integration entry**. This is intentional: each entry owns its credentials, entity selections, publishing interval, and diagnostics.

For example, the same Home Assistant installation can use:

| Destination | Temperature entity | Humidity entity |
|---|---|---|
| OpenWeather | `sensor.outdoor_temperature` | `sensor.outdoor_humidity` |
| Weather Underground | `sensor.pws_temperature` | `sensor.pws_humidity` |
| Windy Stations | `sensor.roof_temperature` | `sensor.roof_humidity` |
| Weathercloud | `sensor.weather_node_temperature` | `sensor.weather_node_humidity` |

These are examples only. Select the entities that actually exist in your Home Assistant instance.

Adding or editing one destination does not intentionally reuse the sensor mapping of another destination. To add another destination, use **Settings → Devices & Services → Add Integration → OpenWeather Publisher**, then choose the destination on the platform selection screen.

---

## Platform overview

| Platform | Connection information | API / upload method | Interval configured by this integration |
|---|---|---|---|
| OpenWeather | API key, station name and location | Weather Stations API 3.0 | Configurable in minutes |
| Weather Underground | PWS Station ID and Station Key | PWS `updateraw` upload | Configurable in minutes |
| Windy Stations | Station ID and station password | Stations API v2 observation endpoint | Minimum 5 minutes |
| Weathercloud | Device WID and Key | Weathercloud API v1.0 | Minimum 10 minutes in this release |
| PWSWeather | PWS Station ID and upload API key | PWSWeather `submitwx` endpoint (WU-compatible fields) | Configurable in minutes |
| CWOP | Assigned CWOP ID and station coordinates | APRS-IS TCP weather packet | Minimum 5 minutes |

**Account limits matter.** This release enforces a 10-minute minimum Weathercloud interval for compatibility with Basic accounts. Pro/Premium one-minute publishing is not enabled in this release. Windy Stations requires at least five minutes between station updates. CWOP reports must not be sent faster than once every five minutes.

### OpenWeather

OpenWeather setup asks for an API key, station name, latitude, longitude, and altitude. The integration checks the stations associated with the API key for a matching external station ID derived from the station name. If it finds a match, it reuses that station; otherwise, it attempts to register a station using the supplied location details. The following step lets you map Home Assistant entities to OpenWeather measurements.

Official reference: [OpenWeather Weather Stations API](https://openweathermap.org/stations).

### Weather Underground

Weather Underground setup uses your Personal Weather Station's **Station ID** and **Station Key**. These are not your OpenWeather credentials. After entering them, select the Weather Underground measurements and their Home Assistant source entities.

Official service: [Weather Underground](https://www.wunderground.com/).

### PWSWeather

PWSWeather uses the Weather Underground-compatible Personal Weather Station measurement set exposed by the integration, including temperature, humidity, wind, pressure, rainfall, dew point, UV, solar radiation, soil/indoor observations, and selected air-quality fields. Only selected fields with valid numeric readings are sent. Confirm the supported fields and units against your PWSWeather station account before enabling less-common observations.

### CWOP

| Measurement | APRS field | Expected source unit / handling |
|---|---|---|
| Wind direction | Course slot | Degrees true; required field, dots if unavailable |
| Wind speed | `/` | m/s converted to mph; required field, dots if unavailable |
| Wind gust | `g` | m/s converted to mph; required field, dots if unavailable |
| Air temperature | `t` | °C converted to °F; required field, dots if unavailable |
| Rainfall — last hour | `r` | mm converted to hundredths of inches |
| Rainfall — last 24 hours | `p` | mm converted to hundredths of inches |
| Rainfall — since midnight | `P` | mm converted to hundredths of inches |
| Relative humidity | `h` | %; 100% is encoded as `h00` |
| Mean sea-level pressure | `b` | hPa converted to tenths of hPa; do not map raw station pressure |

CWOP's APRS weather format uses fixed-width fields. A field that is not selected or available is sent using dot placeholders. The wind direction, wind speed, gust, and temperature positions remain present in the packet.

### Windy Stations

Windy setup uses the **Station ID** and the station-specific password from your Windy Stations account. It does not ask for your OpenWeather API key. The integration sends observations through the Windy Stations API v2 endpoint.

Official portal and documentation:

- [Windy Stations](https://stations.windy.com/)
- [Windy Stations API reference](https://stations.windy.com/api-reference)

### PWSWeather

PWSWeather setup uses the station ID and upload API key shown for your PWSWeather station. The integration sends observations through the PWSWeather `submitwx` endpoint using Weather Underground-compatible parameter names and metric-to-imperial conversions.

Official references: [PWSWeather](https://www.pwsweather.com/) · [PWSWeather FAQ](https://www.pwsweather.com/frequently-asked-questions/)

### CWOP

CWOP setup requires an assigned CWOP station ID (for example `EW1234`) and station coordinates in decimal degrees. The integration transmits an APRS weather packet to `cwop.aprs.net:14580` using the CWOP passcode `-1`. Reporting is limited to one packet every five minutes or slower.

Map a **mean-sea-level pressure (MSLP)** sensor, not raw station pressure. APRS weather packets require fixed-width fields; unavailable readings are represented by dots. TCP transmission does not prove that CWOP/MADIS has quality-checked or published the observation.

Official references: [CWOP](https://wxqa.com/) · [APRS-IS connection specification](https://www.aprs-is.net/connecting.aspx)

## Weathercloud

Weathercloud setup uses the device **WID** and **Key** shown in the Weathercloud device settings. These are separate from credentials for the other platforms. The integration formats selected observations using Weathercloud's API field names and scaling conventions.

Official references:

- [Weathercloud API](https://weathercloud.net/en/api)

---

## Installation

### HACS

If the GitHub repository is available in HACS as a custom repository:

1. Open **HACS → Integrations**.
2. Open the menu and select **Custom repositories**.
3. Add the repository URL: `https://github.com/Kukun7610/OpenWeather_Publisher`.
4. Select **Integration** as the category.
5. Find **OpenWeather Publisher** and install it.
6. Restart Home Assistant.
7. Continue with [Initial setup](#initial-setup).

HACS custom-repository availability and release packaging depend on the repository's current layout and HACS validation. If HACS cannot find the integration, use the manual installation steps below.

### Manual installation

1. Download the release ZIP.
2. Extract the archive.
3. Locate the integration directory containing `manifest.json`, `__init__.py`, and `config_flow.py`.
4. Copy the `openweather_publisher` integration directory into your Home Assistant configuration so the final path is:

```text
/config/
└── custom_components/
    └── openweather_publisher/
        ├── __init__.py
        ├── api.py
        ├── config_flow.py
        ├── const.py
        ├── manifest.json
        ├── sensor.py
        ├── strings.json
        └── translations/
            └── en.json
```

5. Restart Home Assistant.
6. Open **Settings → Devices & Services → Add Integration**.
7. Search for **OpenWeather Publisher**.

Do not copy the outer release wrapper directory into `custom_components`. The directory directly containing `manifest.json` must be named `openweather_publisher`.

---

## Initial setup

Repeat these steps for each publishing destination you want to use.

### Step 1 — Add the integration

1. Open **Settings → Devices & Services**.
2. Select **Add Integration**.
3. Search for **OpenWeather Publisher**.
4. Select the publishing destination from the platform list:
   - OpenWeather
   - Weather Underground
   - Windy Stations
   - Weathercloud
   - PWSWeather
   - CWOP

### Step 2 — Enter destination credentials

Enter the credentials required by the selected platform:

| Selected platform | Required connection details |
|---|---|
| OpenWeather | API key, station name, latitude, longitude, altitude |
| Weather Underground | PWS Station ID, PWS Station Key |
| Windy Stations | Station ID, station password |
| Weathercloud | Device WID, device Key |
| PWSWeather | PWS Station ID, upload API key |
| CWOP | Assigned CWOP ID, latitude, longitude |

For OpenWeather, use an API key that has Weather Stations API access. The integration attempts to find or create the station using the station name and location information.

### Step 3 — Map measurements

The next screen lists the measurements supported by that destination. For every measurement you want to publish:

1. Select the corresponding Home Assistant sensor entity.
2. Check that the entity reports a numeric value.
3. Check that its unit matches the measurement expected by the destination.
4. Leave fields blank when you do not have a suitable sensor.

All measurement selections are optional. You do not need to populate every field.

### Step 4 — Set the publishing interval

Set the interval for that destination. Windy and CWOP cannot be configured faster than five minutes per observation. Weathercloud is enforced at a minimum of 10 minutes in this release.

### Step 5 — Add another destination

To publish to another service, repeat **Add Integration → OpenWeather Publisher** and choose a different destination. Each destination gets its own entry and independent configuration.

---

## Configure or change sensor mappings

1. Open **Settings → Devices & Services**.
2. Find the relevant OpenWeather Publisher entry.
3. Open that entry and select **Configure**.
4. Change the publishing interval or the sensor entities for that entry.
5. Submit the form. Home Assistant reloads the entry to apply the updated settings.

The Configure screen edits the platform associated with the selected entry. It does not change the mappings of the other platform entries.

To change a station's credentials or add a different station, use the relevant platform's setup flow. Do not delete a working entry unless you intend to remove that publisher configuration.

---

## Supported measurements

The measurement selectors are platform-specific. The following lists describe the fields exposed by this integration's v1.7.1 configuration.

### OpenWeather

| Measurement | API field | Expected unit |
|---|---|---|
| Air temperature | `temperature` | °C |
| Relative humidity | `humidity` | % |
| Wind speed | `wind_speed` | m/s |
| Wind gust | `wind_gust` | m/s |
| Wind direction | `wind_deg` | degrees |
| Atmospheric pressure | `pressure` | hPa |
| Rainfall — 1 hour | `rain_1h` | mm |
| Rainfall — 6 hours | `rain_6h` | mm |
| Rainfall — 24 hours | `rain_24h` | mm |
| Snowfall — 1 hour | `snow_1h` | mm |
| Snowfall — 6 hours | `snow_6h` | mm |
| Snowfall — 24 hours | `snow_24h` | mm |
| Dew point | `dew_point` | °C |
| Humidex | `humidex` | °C |
| Heat index | `heat_index` | °C |
| Visibility distance | `visibility_distance` | km |

### Weather Underground

| Measurement | Expected unit |
|---|---|
| Air temperature | °C (converted for PWS upload) |
| Outdoor relative humidity | % |
| Wind speed | m/s (converted for PWS upload) |
| Wind gust | m/s (converted for PWS upload) |
| Wind direction | degrees |
| Atmospheric pressure | hPa (converted for PWS upload) |
| Rainfall — last hour | mm (converted for PWS upload) |
| Dew point | °C (converted for PWS upload) |
| Visibility | km (converted for PWS upload) |
| UV index | index |
| Solar radiation | W/m² |
| Soil temperature | °C (converted for PWS upload) |
| Soil moisture | % |
| Leaf wetness | % |
| Indoor temperature | °C (converted for PWS upload) |
| Indoor relative humidity | % |
| Average wind speed — 2 minutes | m/s (converted for PWS upload) |
| Average wind direction — 2 minutes | degrees |
| Maximum wind gust — 10 minutes | m/s (converted for PWS upload) |
| Daily rainfall | mm (converted for PWS upload) |
| PM2.5, PM10 | µg/m³ |
| Ozone | ppb |
| Carbon monoxide | ppm |
| Nitric oxide, nitrogen dioxide, sulfur dioxide | ppb |

### PWSWeather

PWSWeather uses the Weather Underground-compatible Personal Weather Station measurement set exposed by the integration, including temperature, humidity, wind, pressure, rainfall, dew point, UV, solar radiation, soil/indoor observations, and selected air-quality fields. Only selected fields with valid numeric readings are sent. Confirm the supported fields and units against your PWSWeather station account before enabling less-common observations.

### CWOP

| Measurement | APRS field | Expected source unit / handling |
|---|---|---|
| Wind direction | Course slot | Degrees true; required field, dots if unavailable |
| Wind speed | `/` | m/s converted to mph; required field, dots if unavailable |
| Wind gust | `g` | m/s converted to mph; required field, dots if unavailable |
| Air temperature | `t` | °C converted to °F; required field, dots if unavailable |
| Rainfall — last hour | `r` | mm converted to hundredths of inches |
| Rainfall — last 24 hours | `p` | mm converted to hundredths of inches |
| Rainfall — since midnight | `P` | mm converted to hundredths of inches |
| Relative humidity | `h` | %; 100% is encoded as `h00` |
| Mean sea-level pressure | `b` | hPa converted to tenths of hPa; do not map raw station pressure |

CWOP's APRS weather format uses fixed-width fields. A field that is not selected or available is sent using dot placeholders. The wind direction, wind speed, gust, and temperature positions remain present in the packet.

### Windy Stations

| Measurement | Windy observation field | Expected unit |
|---|---|---|
| Air temperature | `temp` | °C |
| Relative humidity | `humidity` | % |
| Wind speed | `wind` | m/s |
| Wind direction | `winddir` | degrees |
| Wind gust | `gust` | m/s |
| Atmospheric pressure | `pressure` | Pa (converted from hPa) |
| Dew point | `dewpoint` | °C |
| UV index | `uv` | index |
| Last-hour precipitation | `precip` | mm |

## Weathercloud

| Measurement | Weathercloud field | Expected input unit |
|---|---|---|
| Air temperature | `temp` | °C |
| Dew point | `dew` | °C |
| Indoor temperature | `tempin` | °C |
| Relative humidity | `hum` | % |
| Indoor humidity | `humin` | % |
| Atmospheric pressure | `bar` | hPa |
| Wind speed | `wspd` | m/s |
| Wind direction | `wdir` | degrees |
| Daily rainfall | `rain` | mm |
| Rain rate | `rainrate` | mm/h |
| Daily evapotranspiration | `et` | mm |
| Solar radiation | `solarrad` | W/m² |
| UV index | `uvi` | index |
| Soil moisture | `soilmoist` | centibars |
| Leaf wetness | `leafwet` | index |
| US Air Quality Index | `aqi` | index |
| PM2.5, PM10 | `pm25`, `pm10` | µg/m³ |
| Carbon monoxide | `co` | ppb-scale input as expected by Weathercloud |
| Nitric oxide, nitrogen dioxide, sulfur dioxide, ozone | `no`, `no2`, `so2`, `o3` | ppb |
| Environmental noise | `noise` | dB |
| Power supply voltage | `pwrsply` | V |
| Station battery voltage | `battery` | V |

**Important:** Selecting a field does not create a sensor. You must already have a corresponding Home Assistant entity. The integration checks declared units for supported measurements and skips incompatible sensors rather than silently sending incorrect values. Weathercloud soil moisture is mapped in centibars; do not select a percentage sensor unless it actually reports the unit expected by your station data. Weathercloud CO is in ppb, while Weather Underground/PWSWeather CO is in ppm.

---

## Publishing intervals

The interval is configured separately for each platform entry.

- **OpenWeather:** configured in minutes.
- **Weather Underground:** configured in minutes.
- **Windy Stations:** minimum 5 minutes.
- **Weathercloud:** the integration enforces a 10-minute minimum in this release.

At each scheduled cycle, the integration:

1. Reads the selected Home Assistant entities for that platform.
2. Skips unselected entities.
3. Checks that selected entities exist and are available.
4. Converts their states to numeric values.
5. Validates supported ranges for selected fields.
6. Builds the platform-specific observation payload.
7. Sends the upload request.
8. Updates the platform's diagnostic entities and logs.

If no valid measurements are selected or available, that platform's upload is skipped.

---

## Diagnostics

Each configured platform exposes diagnostic sensor entities for:

- **Upload status**
- **Last successful upload**

The upload-status entity includes additional attributes such as:

- Last upload attempt
- Last successful upload
- Last error
- Last HTTP status
- Last response (where provided by the platform)
- Last processed measurement values
- Selected source entities
- Successful upload count
- Failed upload count

The OpenWeather entry also exposes its registered **Station ID**.

Diagnostic entity names are platform-specific for Weather Underground, Windy, and Weathercloud. OpenWeather retains the legacy diagnostic naming for compatibility.

---

## Troubleshooting

### A platform does not appear in the setup selector

Confirm that the installed integration files are from the same release and that Home Assistant has been restarted after replacing the integration files.

### No valid measurements

- Confirm that the selected sensor entity exists.
- Check that its state is not `unknown` or `unavailable`.
- Check that its state can be interpreted as a number.
- Verify the measurement unit and scale.
- Review the upload-status diagnostic attributes and Home Assistant logs.

### OpenWeather authentication or station error

- Confirm that the API key is valid and has Weather Stations API access.
- Confirm that the station registration details are correct.
- Check the Home Assistant log for the HTTP response and integration error.

### Weather Underground upload rejected

Check the PWS Station ID and Station Key. Do not use the OpenWeather API key in these fields.

### Windy upload rejected

Check the Windy station ID and its station-specific password. Confirm that the station is active and that the configured interval respects Windy's minimum update frequency.

### Weathercloud upload rejected

Check the device WID and Key. Confirm that your account plan permits the configured update interval and that measurement values use the expected units and ranges.

### Upload accepted, but measurements are not visible

An accepted HTTP response is not the same as independently verifying that the measurement appears in a provider's station history or public display. Check the provider's station dashboard, timestamps, units, and service documentation.

### Existing OpenWeather configuration after upgrading

Version 1.7.1 includes a migration for older OpenWeather config entries. Back up Home Assistant before upgrading. Do not delete the existing entry as a routine upgrade step; first confirm that it loads and its selected entities are still present.

---

## Security and privacy

- Do not commit API keys, station passwords, PWS keys, Weathercloud keys, or private station details to GitHub.
- Do not share unredacted Home Assistant logs or screenshots.
- Remove credentials and private entity IDs before opening a public issue.
- If a credential is exposed, revoke or rotate it with the relevant provider.
- Keep Home Assistant and the integration updated.

## Requirements

- A supported Home Assistant installation.
- At least one supported weather-platform account and a registered station/device.
- Numeric Home Assistant sensor entities for the measurements you want to publish.
- Outbound network access from Home Assistant to the selected provider's API.

## Contributing

Bug reports, feature requests, and pull requests are welcome.

When reporting an issue, include:

1. The OpenWeather Publisher version.
2. The affected platform.
3. The relevant error message or redacted Home Assistant log.
4. The measurement name and source entity's unit (do not include private credentials).

## License

This project is distributed under the MIT License.

---

<p align="center"><strong>OpenWeather Publisher — your Home Assistant weather data, shared with six weather networks.</strong> 🌍</p>



## Ambient Weather status

Ambient Weather's public developer API documents retrieval of station observations. Its custom upload protocol is designed for compatible physical consoles sending data to a receiver; it does not establish a supported Home Assistant-to-AmbientWeather.net cloud publishing endpoint. Direct Ambient Weather cloud publishing is not enabled in v1.7.1. We will only add it when an authorised, documented third-party upload route is verified.


## v1.7.1 reliability corrections

- Weathercloud humidity and indoor humidity are transmitted as plain percentages (0–100), not multiplied by ten. Weathercloud Basic-compatible publishing is limited to a minimum 10-minute interval in this release.
- Windy Stations API v2 uses `humidity`, `pressure` in Pa, `precip` from the selected last-hour rainfall sensor, and an explicit software type. Upload success and failure responses are logged.
- Weathercloud requires its documented `200` response body; an empty or non-success body is no longer treated as success.
- Sensor values must be finite numbers. CWOP coordinate rounding and fixed-width numeric fields are guarded against overflow; login rejection is reported, and logs distinguish transmission from provider ingestion.
- Windy and Weathercloud now log skipped uploads, accepted uploads and failures.

### Verification scope

This release is syntax-checked and tested with deterministic mocked HTTP/APRS responses and payload boundary tests. No live credentials or provider account data are included. Live ingestion at each external provider must still be confirmed in that provider's station dashboard.


## v1.7.2 logging and Weathercloud electrical telemetry

- Consistent publisher-prefixed INFO/WARNING/ERROR messages across all six publishers.
- DEBUG messages show selected/valid field names and payload field names only; credentials and raw measurement values are not logged.
- Every configured publisher logs scheduler registration and each publishing attempt.
- An unexpected exception in one publisher is isolated so other publishers remain scheduled.
- PWSWeather now logs skipped attempts when no valid measurements are selected.
- Weathercloud sensor selection labels clearly separate electrical telemetry (station battery and power-supply voltage) from air-quality measurements.
- Weathercloud electrical voltage fields accept 0–24 V. They represent weather-station power/battery telemetry, not traction-battery pack voltage, SOC, SOH, or individual cell voltages.
- The existing Weathercloud PM and gas pollutant fields remain available with explicit unit labels.


## Enabling detailed Home Assistant logs

The integration writes INFO-level attempt/result messages for each enabled publisher. To see sensor collection and payload-structure DEBUG messages, add the following to `configuration.yaml` (merge it with any existing `logger:` section rather than creating a duplicate):

```yaml
logger:
  default: warning
  logs:
    custom_components.openweather_publisher: debug
```

Restart Home Assistant after changing logger configuration. DEBUG output intentionally includes selected field names, valid field names, missing/invalid mapping details and payload field names, but does not log API keys, station passwords, raw measurement values, or full authenticated request URLs.


## Home Assistant DEBUG logging

The integration writes publisher-prefixed INFO messages for every scheduled publishing attempt and its result. To see DEBUG details about selected/valid sensor field names and prepared payload field names, merge this into your existing `configuration.yaml`:

```yaml
logger:
  default: warning
  logs:
    custom_components.openweather_publisher: debug
```

Restart Home Assistant after changing logger settings. DEBUG logging deliberately avoids credentials, authenticated URLs and raw sensor measurement values.

## Weathercloud electrical telemetry

Weathercloud exposes station battery voltage and power-supply voltage fields, each limited to 0–24 V. These are presented under clearly labelled electrical telemetry mappings. They are not fields for EV traction-battery pack voltage, battery SOC, SOH, or individual cell voltages; those measurements are not represented by documented Weathercloud parameters.
