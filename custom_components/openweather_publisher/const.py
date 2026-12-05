"""Constants for OpenWeather Publisher."""
from datetime import timedelta

DOMAIN = "openweather_publisher"
NAME = "OpenWeather Publisher"
DEFAULT_STATION_NAME = "MB-CAP Weather Station"
DEFAULT_TEMP_ENTITY = "sensor.jk_bms_1_ambient_temperature"
DEFAULT_HUMIDITY_ENTITY = "sensor.jk_bms_1_ambient_humidity"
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

# Optional Home Assistant source entities mapped to OpenWeather station fields.
SENSOR_FIELDS = {
    "temperature": ("Air temperature", "temperature", "°C"),
    "humidity": ("Relative humidity", "humidity", "%"),
    "wind_speed": ("Wind speed", None, "m/s"),
    "wind_gust": ("Wind gust", None, "m/s"),
    "wind_deg": ("Wind direction", None, "°"),
    "pressure": ("Atmospheric pressure", "pressure", "hPa"),
    "rain_1h": ("Rainfall – last hour", None, "mm"),
    "rain_6h": ("Rainfall – last 6 hours", None, "mm"),
    "rain_24h": ("Rainfall – last 24 hours", None, "mm"),
    "snow_1h": ("Snowfall – last hour", None, "mm"),
    "snow_6h": ("Snowfall – last 6 hours", None, "mm"),
    "snow_24h": ("Snowfall – last 24 hours", None, "mm"),
    "dew_point": ("Dew point", "temperature", "°C"),
    "humidex": ("Humidex", None, "°C"),
    "heat_index": ("Heat index", None, "°C"),
    "visibility_distance": ("Visibility distance", None, "km"),
}
