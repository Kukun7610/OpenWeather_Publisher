<p align="center"><img src="logo.png" alt="MB-CAP OpenWeather Publisher logo" width="180"></p>
<h1 align="center">MB-CAP OpenWeather Publisher</h1>
<p align="center">Publish Home Assistant temperature and humidity sensors to OpenWeather Weather Stations API 3.0.</p>

[![HACS](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz/)

## HACS installation

1. Open **HACS → Integrations**.
2. Select the three-dot menu → **Custom repositories**.
3. Add `https://github.com/Kukun7610/OpenWeather_Publisher` and choose **Integration**.
4. Find **MB-CAP OpenWeather Publisher** and install it.
5. Restart Home Assistant.
6. Open **Settings → Devices & services → Add integration** and search for **MB-CAP OpenWeather Publisher**.

## Features

- Publishes temperature and relative humidity from Home Assistant entities.
- Defaults: `sensor.ambient_temperature` and `sensor.ambient_humidity`.
- Default station: `MB-CAP Weather Station`.
- Default publishing interval: 1 minute.
- Stores the OpenWeather station ID and provides upload diagnostics.

## Requirements and setup

- Home Assistant 2024.1.0 or newer.
- OpenWeather account with **Weather Stations API 3.0** access. A normal weather API key may not have this entitlement.
- Actual station latitude, longitude and altitude.
- Temperature in Celsius and humidity in percent.

Enter the API key directly in the Home Assistant config flow. Do not commit it to GitHub or share it in chat. Home Assistant stores it in local config-entry storage; protect your HA configuration and backups.

## API behavior

The integration submits timestamped temperature and humidity measurements to OpenWeather Weather Stations API 3.0. A successful API response does not guarantee immediate appearance in public weather maps or use in forecasts.

## Troubleshooting

- **Authentication error:** confirm Weather Stations API 3.0 access is enabled for your OpenWeather account.
- **Missing sensor values:** check the entity IDs and ensure both states are numeric.
- **Invalid data:** temperature must be Celsius and humidity must be between 0 and 100.
- **Upload failure:** inspect the integration Upload status entity and its `last_error` attribute.

## Repository layout

```text
hacs.json
logo.png
custom_components/mbcap_openweather/
  __init__.py  api.py  config_flow.py  const.py  manifest.json  sensor.py
  brand/icon.png  brand/logo.png
  translations/en.json
```

[OpenWeather Weather Stations API 3.0 documentation](https://openweathermap.org/api/stations)

Community integration; not affiliated with OpenWeather or Home Assistant.
