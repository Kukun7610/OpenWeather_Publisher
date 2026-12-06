"""Constants for OpenWeather Publisher."""
from datetime import timedelta

DOMAIN = "openweather_publisher"
NAME = "OpenWeather Publisher"
DEFAULT_STATION_NAME = "My Weather Station"
DEFAULT_INTERVAL = 5
MIN_INTERVAL = 1
MAX_INTERVAL = 1440
BASE_URL = "https://api.openweathermap.org/data/3.0"
WU_UPLOAD_URL = "https://weatherstation.wunderground.com/weatherstation/updateweatherstation.php"

CONF_API_KEY = "api_key"
CONF_STATION_NAME = "station_name"
CONF_EXTERNAL_ID = "external_id"
CONF_LATITUDE = "latitude"
CONF_LONGITUDE = "longitude"
CONF_ALTITUDE = "altitude"
CONF_INTERVAL = "interval"
CONF_STATION_ID = "station_id"
CONF_PLATFORMS = "platforms"
CONF_WU_STATION_ID = "wu_station_id"
CONF_WU_STATION_KEY = "wu_station_key"
CONF_WU_INTERVAL = "wu_interval"

PLATFORMS = ["sensor"]
UPDATE_INTERVAL = timedelta(minutes=DEFAULT_INTERVAL)

# Shared set of source measurements. Each publishing platform has its own
# independent entity mapping, stored with an "ow_" or "wu_" prefix.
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
