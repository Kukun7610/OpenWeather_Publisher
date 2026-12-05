"""Constants for MB-CAP OpenWeather Publisher."""
from datetime import timedelta

DOMAIN = "mbcap_openweather"
NAME = "MB-CAP OpenWeather Publisher"
DEFAULT_STATION_NAME = "MB-CAP Weather Station"
DEFAULT_TEMP_ENTITY = "sensor.ambient_temperature"
DEFAULT_HUMIDITY_ENTITY = "sensor.ambient_humidity"
DEFAULT_INTERVAL = 1
MIN_INTERVAL = 1
MAX_INTERVAL = 1440
BASE_URL = "https://api.openweathermap.org/data/3.0"
CONF_API_KEY = "api_key"
CONF_STATION_NAME = "station_name"
CONF_EXTERNAL_ID = "external_id"
CONF_LATITUDE = "latitude"
CONF_LONGITUDE = "longitude"
CONF_ALTITUDE = "altitude"
CONF_TEMP_ENTITY = "temperature_entity"
CONF_HUMIDITY_ENTITY = "humidity_entity"
CONF_INTERVAL = "interval"
CONF_STATION_ID = "station_id"
PLATFORMS = ["sensor"]
UPDATE_INTERVAL = timedelta(minutes=DEFAULT_INTERVAL)
