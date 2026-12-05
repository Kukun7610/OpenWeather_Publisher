<p align="center"><img src="logo.png" alt="OpenWeather Publisher logo" width="180"></p>
<h1 align="center">OpenWeather Publisher</h1>
<p align="center">Publish selected Home Assistant weather-station measurements to OpenWeather Weather Stations API 3.0.</p>

[![HACS](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz/)
[![Version](https://img.shields.io/badge/version-1.4.1-blue.svg)](https://github.com/Kukun7610/OpenWeather_Publisher/releases)

## What's new in 1.4.1

- Improved entity lookup, including legacy configuration keys.
- Added clearer diagnostics when an entity is missing, unavailable, or has an invalid value.
- Added logging to show which entities and numeric readings are being processed.
- Preserved the openweather_publisher integration domain and existing station configuration.

# 🌦️ OpenWeather Publisher

**Publish your local weather station data from Home Assistant to OpenWeather Weather Stations API 3.0.**

OpenWeather Publisher is a custom integration for [Home Assistant](https://www.home-assistant.io/) that connects your local weather sensors to the [OpenWeather Weather Stations API 3.0](https://openweathermap.org/stations).

It allows you to select existing Home Assistant sensor entities, configure an automatic publishing interval, and transmit your local environmental measurements to your registered OpenWeather weather station.

Whether your weather data comes from ESPHome, ESP32, DIY weather stations, or other Home Assistant-compatible sensors, OpenWeather Publisher provides a simple way to share your measurements with OpenWeather.

---

## ✨ Features

- **Flexible Sensor Selection** – Select your existing Home Assistant sensor entities.
- **Automatic Publishing** – Automatically uploads measurements at a configurable interval.
- **Multiple Weather Parameters** – Supports temperature, humidity, pressure, wind, rainfall, and other environmental measurements.
- **OpenWeather API 3.0** – Integrates with the OpenWeather Weather Stations API.
- **Upload Diagnostics** – Monitor publishing status, last upload time, errors, and upload statistics.
- **Sensor Validation** – Checks sensor availability and validates measurement values before uploading.
- **ESPHome Compatible** – Works with weather sensors exposed through ESPHome and Home Assistant.
- **Configurable Integration** – Configure the API key, station, sensor entities, and publishing interval through Home Assistant.

---

## 📊 Supported Measurements

| Measurement | API Field | Unit |
|---|---|---|
| Air Temperature | `temperature` | °C |
| Relative Humidity | `humidity` | % |
| Wind Speed | `wind_speed` | m/s |
| Wind Gust | `wind_gust` | m/s |
| Wind Direction | `wind_deg` | ° |
| Atmospheric Pressure | `pressure` | hPa |
| Rainfall (1 hour) | `rain_1h` | mm |
| Rainfall (6 hours) | `rain_6h` | mm |
| Rainfall (24 hours) | `rain_24h` | mm |
| Snowfall (1 hour) | `snow_1h` | mm |
| Snowfall (6 hours) | `snow_6h` | mm |
| Snowfall (24 hours) | `snow_24h` | mm |
| Dew Point | `dew_point` | °C |
| Humidex | `humidex` | °C |
| Heat Index | `heat_index` | °C |
| Visibility Distance | `visibility_distance` | km |

Only configured and valid sensor measurements are included in an upload.

---

## 🏠 Example Setup

A typical installation can use:

- ESP32 or ESP8266
- ESPHome
- DHT11, DHT22, BME280, or other compatible environmental sensors
- Home Assistant
- OpenWeather Weather Station account

### Example Sensor Configuration

| Parameter | Home Assistant Entity |
|---|---|
| Temperature | `sensor.temperature` |
| Humidity | `sensor.humidity` |
| Atmospheric Pressure | `sensor.am_pressure` |
| Dew Point | `sensor.dew_point` |
| Wind Direction | `sensor.wind_dir` |
| UV Index | `sensor.uv_index` |
| Wind Speed | `sensor.eind_spped` |


The integration reads the current sensor values directly from Home Assistant.

---

## 📦 Installation

### Manual Installation

1. Download the latest release ZIP.
2. Extract the archive.
3. Copy the `openweather_publisher` directory into your Home Assistant configuration:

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
        └── translations/
```

4. Restart Home Assistant.
5. Navigate to **Settings → Devices & Services**.
6. Select **Add Integration**.
7. Search for **OpenWeather Publisher**.
8. Enter your OpenWeather API key and station details.
9. Select your temperature and humidity sensor entities.
10. Configure your publishing interval.

---

## 🔑 OpenWeather API Setup

1. Create an account at [OpenWeather](https://openweathermap.org/).
2. Register a weather station using the Weather Stations API.
3. Obtain your Station ID.
4. Generate an API key with the required Weather Stations API access.
5. Enter the credentials into OpenWeather Publisher.

**Security:** Never publish your API key in GitHub repositories, screenshots, logs, or public discussions.

---

## ⏱️ Publishing Interval

The integration supports configurable periodic publishing.

Default interval:

```text
1 minute
```

At each publishing cycle, the integration:

1. Reads the configured Home Assistant sensor entities.
2. Checks whether the sensors are available.
3. Validates their numerical values.
4. Builds a measurement payload.
5. Sends the measurements to OpenWeather.
6. Updates its diagnostic information.

---

## 🔍 Diagnostics and Monitoring

OpenWeather Publisher provides diagnostic information to help monitor the integration.

Depending on the installed version, available diagnostic information includes:

- Publishing status
- Last upload timestamp
- Last upload error
- Last HTTP response status
- Number of successful uploads
- Number of failed uploads
- Selected source sensor entities
- Last measurement values

These diagnostics help distinguish between Home Assistant sensor problems, configuration problems, and API communication errors.

---

## 🛠️ Troubleshooting

### No valid measurements

Check that:

- The selected sensor entities exist.
- Their states are numeric.
- They are not `unknown` or `unavailable`.
- Their values use the expected measurement units.

### HTTP 401 – Unauthorized

Check your OpenWeather API key and ensure it has the required API access.

### HTTP 400 – Bad Request

Check the station ID, measurement payload, and supported measurement fields.

### Measurements not appearing in OpenWeather

A successful HTTP 204 response indicates that the upload request was accepted. It does not independently confirm that measurements are visible through the retrieval API.

Check the station configuration, API documentation, measurement timestamps, and OpenWeather service status.

---

## 🧰 Requirements

- Home Assistant
- OpenWeather account
- Registered OpenWeather Weather Station
- OpenWeather Weather Stations API 3.0 access
- Numeric Home Assistant sensor entities for the measurements you want to publish

---

## 🗺️ Project Roadmap

Potential future improvements:

- [ ] Home Assistant HACS compatibility
- [ ] Expanded weather sensor support
- [ ] Improved upload history
- [ ] Advanced API diagnostics
- [ ] Measurement retry and recovery improvements
- [ ] Additional unit conversion options
- [ ] Multiple weather station support
- [ ] Enhanced monitoring dashboard

---

## 📜 License

This project is distributed under the MIT license.

---

## 🤝 Contributions

Contributions, bug reports, feature requests, and suggestions are welcome.

If you encounter an issue:

1. Check the troubleshooting section.
2. Review the Home Assistant logs.
3. Open a GitHub issue with the integration version and relevant error messages.
4. Remove API keys, access tokens, and other credentials before sharing logs.

---

**OpenWeather Publisher – Connect your local weather data to OpenWeather, directly from Home Assistant.** 🌍
