<p align="center"><img src="logo.png" alt="OpenWeather Publisher logo" width="180"></p>
<h1 align="center">OpenWeather Publisher</h1>
<p align="center">Publish selected Home Assistant weather measurements to OpenWeather and Weather Underground PWS.</p>

[![HACS](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz/)
[![Version](https://img.shields.io/badge/version-1.5.6-blue.svg)](https://github.com/Kukun7610/OpenWeather_Publisher/releases)

## What's new in 1.5.6

- Added support for **Weather Underground Personal Weather Station (PWS)** alongside OpenWeather Weather Stations API 3.0.
- Added separate sensor/entity selection for each publishing platform.
- Added independent publishing intervals and platform-specific upload diagnostics.
- Added the ability to configure the second platform later through **Add Integration**, without replacing the existing platform configuration.
- Improved multi-platform configuration so OpenWeather and Weather Underground settings can coexist in one OpenWeather Publisher config entry.
- Kept compatibility with existing OpenWeather Publisher configurations.

## 🌦️ About OpenWeather Publisher

OpenWeather Publisher is a custom integration for [Home Assistant](https://www.home-assistant.io/) that publishes measurements from your local weather sensors to one or both of these services:

- [OpenWeather Weather Stations API 3.0](https://openweathermap.org/stations)
- [Weather Underground Personal Weather Station (PWS)](https://www.wunderground.com/)

You can select the Home Assistant entities used for each platform independently. For example, you can publish one temperature and humidity sensor to OpenWeather and choose different temperature, humidity, wind, or pressure entities for Weather Underground.

The integration works with sensors exposed through ESPHome, ESP32/ESP8266 projects, DIY weather stations, and other Home Assistant integrations.

---

## ✨ Features

- **Two publishing platforms** – OpenWeather, Weather Underground PWS, or both.
- **Independent entity selection** – Configure a separate Home Assistant entity for each supported measurement on each platform.
- **Independent publishing intervals** – Set the OpenWeather and Weather Underground upload schedules separately.
- **Add a platform later** – If you initially configure only one service, use Add Integration again to add the other service.
- **Automatic publishing** – Uploads configured measurements at the selected interval.
- **Measurement validation** – Checks sensor availability and numeric values before publishing.
- **Unit conversion** – Converts supported measurements to the units expected by the destination platform.
- **Platform-specific diagnostics** – View publishing status, last successful upload, and errors for each service.
- **ESPHome compatible** – Uses existing Home Assistant sensor entities; no special ESPHome firmware is required.

## 🔀 Platform configuration at a glance

| Setting | OpenWeather | Weather Underground |
|---|---|---|
| Destination | OpenWeather Weather Stations API 3.0 | Weather Underground PWS |
| Credentials | API key and Station ID | PWS Station ID and Station Key |
| Sensor selection | Separate OpenWeather entity mapping | Separate Weather Underground entity mapping |
| Publishing interval | Configured independently | Configured independently |
| Diagnostics | OpenWeather upload status | Weather Underground upload status |

**Important:** The two platforms do not share a sensor mapping or publishing interval. Changing an entity or interval for one platform does not change the other platform's configuration.

---

## 🌤️ Configure OpenWeather

### 1. Prepare your OpenWeather station

1. Create or sign in to your [OpenWeather account](https://openweathermap.org/).
2. Register a weather station using the Weather Stations service.
3. Obtain the station's **Station ID**.
4. Make sure your API key has access to the Weather Stations API.

### 2. Add OpenWeather Publisher

1. In Home Assistant, open **Settings → Devices & Services**.
2. Select **Add Integration**.
3. Search for **OpenWeather Publisher**.
4. Select **OpenWeather** as the platform to configure.
5. Enter your OpenWeather API key and Station ID. Enter station details if the configuration flow requests them.
6. Continue to the OpenWeather sensor selection step.

### 3. Select OpenWeather entities

Choose the Home Assistant entity for each measurement you want to send to OpenWeather. Leave measurements unselected if you do not have a suitable sensor.

Example:

| OpenWeather measurement | Example Home Assistant entity |
|---|---|
| Temperature | `sensor.outdoor_temperature` |
| Humidity | `sensor.outdoor_humidity` |
| Pressure | `sensor.outdoor_pressure` |
| Wind speed | `sensor.wind_speed` |
| Wind direction | `sensor.wind_direction` |
| Rainfall | `sensor.rainfall` |

Set the **OpenWeather publishing interval** when prompted. This interval applies only to OpenWeather.

---

## 🌧️ Configure Weather Underground

Weather Underground publishing uses your Weather Underground **Personal Weather Station (PWS)** credentials. These are separate from your OpenWeather API key and Station ID.

### 1. Get your PWS credentials

1. Sign in to [Weather Underground](https://www.wunderground.com/).
2. Register or open your Personal Weather Station.
3. Locate your PWS **Station ID** and **Station Key**.
4. Keep both values private. Do not place them in a public GitHub repository or screenshots.

### 2. Add Weather Underground to the existing integration

If OpenWeather Publisher is already configured:

1. Go to **Settings → Devices & Services**.
2. Select **Add Integration**.
3. Search for **OpenWeather Publisher** again.
4. Choose **Weather Underground** as the platform to add.
5. Enter your PWS Station ID and Station Key.
6. Continue to the Weather Underground sensor selection step.

The integration adds the missing platform to the existing OpenWeather Publisher configuration. You do not need to remove or recreate your OpenWeather setup.

If you are setting up the integration for the first time, you can choose Weather Underground alone or configure both platforms during the initial setup.

### 3. Select Weather Underground entities

Choose the Home Assistant entity for each Weather Underground measurement offered by the configuration flow. These selections are independent of the OpenWeather entity selections.

Example:

| Weather Underground measurement | Example Home Assistant entity |
|---|---|
| Outdoor temperature | `sensor.pws_temperature` |
| Relative humidity | `sensor.pws_humidity` |
| Wind speed | `sensor.pws_wind_speed` |
| Wind gust | `sensor.pws_wind_gust` |
| Wind direction | `sensor.pws_wind_direction` |
| Atmospheric pressure | `sensor.pws_pressure` |
| Rainfall | `sensor.pws_rainfall` |
| Dew point | `sensor.pws_dew_point` |

Set the **Weather Underground publishing interval** separately. It does not change the OpenWeather interval.

### Unit handling

Weather Underground PWS uploads use the units expected by its upload protocol. The integration converts supported values from the Home Assistant sensor units where required (for example, temperature from °C to °F, wind speed from m/s to mph, and pressure from hPa to inHg).

Make sure each selected entity reports a valid numeric value and has a measurement unit appropriate for the selected measurement.

---

## ➕ Configure both platforms

You can use either service on its own, or publish to both:

- **OpenWeather only:** configure OpenWeather credentials, entity mappings, and interval.
- **Weather Underground only:** configure PWS credentials, entity mappings, and interval.
- **Both:** configure one platform, then add the other platform through **Add Integration**, or select both during the initial setup if offered.

Each platform keeps its own credentials, entity selections, interval, and upload diagnostics. A problem with one platform should not prevent the other platform's publishing cycle from running.

---

## 📊 OpenWeather supported measurements

The OpenWeather configuration supports the following measurement fields when corresponding sensors are selected:

| Measurement | API field | Unit |
|---|---|---|
| Air temperature | `temperature` | °C |
| Relative humidity | `humidity` | % |
| Wind speed | `wind_speed` | m/s |
| Wind gust | `wind_gust` | m/s |
| Wind direction | `wind_deg` | ° |
| Atmospheric pressure | `pressure` | hPa |
| Rainfall (1 hour) | `rain_1h` | mm |
| Rainfall (6 hours) | `rain_6h` | mm |
| Rainfall (24 hours) | `rain_24h` | mm |
| Snowfall (1 hour) | `snow_1h` | mm |
| Snowfall (6 hours) | `snow_6h` | mm |
| Snowfall (24 hours) | `snow_24h` | mm |
| Dew point | `dew_point` | °C |
| Humidex | `humidex` | °C |
| Heat index | `heat_index` | °C |
| Visibility distance | `visibility_distance` | km |

Only selected, available, and valid measurements are included in an upload. The Weather Underground entity picker presents its own supported measurement options.

---

## 📦 Installation

### HACS

If the repository is available in your HACS custom repositories:

1. Open **HACS → Integrations**.
2. Open the menu and choose **Custom repositories**.
3. Add the repository URL: `https://github.com/Kukun7610/OpenWeather_Publisher`
4. Select **Integration** as the category.
5. Find **OpenWeather Publisher** and install it.
6. Restart Home Assistant.
7. Add the integration from **Settings → Devices & Services**.

### Manual installation

1. Download the latest release ZIP.
2. Extract the archive.
3. Copy the `openweather_publisher` directory into:

```text
/config/
└── custom_components/
    └── openweather_publisher/
```

4. Restart Home Assistant.
5. Navigate to **Settings → Devices & Services → Add Integration**.
6. Search for **OpenWeather Publisher** and follow the platform configuration steps above.

---

## ⏱️ Publishing intervals

Each platform has its own configurable interval:

- **OpenWeather interval:** controls how often measurements are sent to OpenWeather.
- **Weather Underground interval:** controls how often measurements are sent to Weather Underground.

The interval is configured in the platform's setup flow. Use the value shown by Home Assistant for your installed version; do not assume that changing one platform's interval changes the other.

At each publishing cycle, the integration reads the selected entities, validates their states and values, prepares the platform-specific payload, sends the upload request, and updates the corresponding diagnostics.

---

## 🔍 Diagnostics and monitoring

The integration provides platform-specific diagnostic information. Depending on the installed version, this may include:

- Publishing status
- Last successful upload timestamp
- Last upload error
- Last HTTP response status
- Successful and failed upload counts
- Selected source entities
- Last processed measurement values

Check the diagnostics for the affected platform when troubleshooting. An OpenWeather upload result does not indicate whether a Weather Underground upload succeeded, and vice versa.

---

## 🛠️ Troubleshooting

### A platform is already configured

OpenWeather Publisher uses one integration entry for its configured publishing platforms. To add the other platform, go to **Add Integration → OpenWeather Publisher** and select the platform that is not yet configured. If both platforms are already configured, a second duplicate configuration is not required.

### No valid measurements

- Confirm that the selected Home Assistant entities exist.
- Check that each entity is available and has a numeric state.
- Ensure the entity is reporting the expected measurement, not a string or text value.
- Check the entity's unit of measurement.
- Review the Home Assistant logs for the platform-specific warning.

### OpenWeather HTTP 401 – Unauthorized

Check the OpenWeather API key and confirm that it has the required Weather Stations API access.

### OpenWeather HTTP 400 – Bad Request

Check the OpenWeather Station ID, selected measurements, and payload values.

### Weather Underground credentials rejected

Check the PWS Station ID and Station Key. These are not the same as the OpenWeather API key and Station ID.

### Upload accepted, but measurements are not visible

A successful HTTP response means the receiving service accepted the request at the HTTP level. It does not, by itself, prove that the measurement is visible in the service's history or public display. Check the station credentials, timestamps, measurement units, service documentation, and station data view.

---

## 🔐 Security

- Never commit API keys, PWS Station Keys, station credentials, or private sensor/entity IDs to GitHub.
- Do not include credentials in screenshots, issue reports, or shared logs.
- If a credential has been exposed, revoke or regenerate it with the service provider.
- Keep your Home Assistant installation and integration updated.

---

## 🧰 Requirements

- Home Assistant
- One or both destination accounts:
  - OpenWeather account with Weather Stations API 3.0 access and a registered station
  - Weather Underground account with a registered Personal Weather Station
- Numeric Home Assistant sensor entities for the measurements you want to publish

---

## 🗺️ Project roadmap

Potential future improvements:

- [ ] Expanded weather sensor support
- [ ] Improved upload history
- [ ] Advanced API diagnostics
- [ ] Measurement retry and recovery improvements
- [ ] Additional unit conversion options
- [ ] Multiple station profiles per publishing platform
- [ ] Enhanced monitoring dashboard

---

## 📜 License

This project is distributed under the MIT license.

## 🤝 Contributions

Contributions, bug reports, feature requests, and suggestions are welcome.

When reporting an issue:

1. Include the integration version.
2. Describe which platform is affected.
3. Include relevant Home Assistant log messages.
4. Remove API keys, PWS Station Keys, station IDs, and private entity IDs before sharing logs.

---

**OpenWeather Publisher – Publish your local weather data to OpenWeather and Weather Underground, directly from Home Assistant.** 🌍
