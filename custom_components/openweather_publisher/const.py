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
WINDY_API_URL = "https://stations.windy.com/api/v2/observation/update"
WEATHERCLOUD_API_URL = "https://api.weathercloud.net/v01/set"
PWSWEATHER_API_URL = "https://pwsupdate.pwsweather.com/api/v1/submitwx"
CWOP_HOST = "cwop.aprs.net"
CWOP_PORT = 14580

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
CONF_WINDY_STATION_ID = "windy_station_id"
CONF_WINDY_PASSWORD = "windy_station_password"
CONF_WINDY_INTERVAL = "windy_interval"
CONF_WC_WID = "weathercloud_wid"
CONF_WC_KEY = "weathercloud_key"
CONF_WC_INTERVAL = "weathercloud_interval"
CONF_PWS_STATION_ID = "pwsweather_station_id"
CONF_PWS_STATION_KEY = "pwsweather_station_key"
CONF_PWS_INTERVAL = "pwsweather_interval"
CONF_CWOP_STATION_ID = "cwop_station_id"
CONF_CWOP_LATITUDE = "cwop_latitude"
CONF_CWOP_LONGITUDE = "cwop_longitude"
CONF_CWOP_INTERVAL = "cwop_interval"

PLATFORMS = ["sensor"]
UPDATE_INTERVAL = timedelta(minutes=DEFAULT_INTERVAL)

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
    # Weather Underground-only PWS fields (documented upload protocol)
    "uv": ("UV index", None, "index"),
    "solar_radiation": ("Solar radiation", None, "W/m²"),
    "soil_temperature": ("Soil temperature", "temperature", "°C"),
    "soil_moisture": ("Soil moisture", None, "%"),
    "leaf_wetness": ("Leaf wetness", None, "%"),
    "indoor_temperature": ("Indoor temperature", "temperature", "°C"),
    "indoor_humidity": ("Indoor humidity", None, "%"),
    "wind_speed_avg_2m": ("2-minute average wind speed", None, "m/s"),
    "wind_direction_avg_2m": ("2-minute average wind direction", None, "°"),
    "wind_gust_10m": ("10-minute wind gust", None, "m/s"),
    "rain_daily": ("Daily rainfall", None, "mm"),
    "aq_pm25": ("PM2.5 concentration", None, "µg/m³"),
    "aq_pm10": ("PM10 concentration", None, "µg/m³"),
    "aq_ozone": ("Ozone concentration", None, "ppb"),
    "aq_co": ("Carbon monoxide", None, "ppm"),
    "aq_no": ("Nitric oxide", None, "ppb"),
    "aq_no2": ("Nitrogen dioxide", None, "ppb"),
    "aq_so2": ("Sulfur dioxide", None, "ppb"),
    # Additional Weathercloud observations
    "et_daily": ("Evapotranspiration – daily total", None, "mm"),
    "rain_rate": ("Rain rate", None, "mm/h"),
    "aqi": ("Air quality index (US AQI)", None, "index"),
    "noise": ("Environmental noise", None, "dB"),
    "power_supply": ("Power supply voltage", None, "V"),
    "station_battery": ("Station battery voltage", None, "V"),
    "soil_moisture_cb": ("Soil moisture", None, "centibars"),
    "leaf_wetness_index": ("Leaf wetness index", None, "index"),
} 

OPENWEATHER_FIELDS = (
    "temperature", "humidity", "wind_speed", "wind_gust", "wind_deg",
    "pressure", "rain_1h", "rain_6h", "rain_24h", "snow_1h", "snow_6h",
    "snow_24h", "dew_point", "humidex", "heat_index", "visibility_distance",
)
WEATHER_UNDERGROUND_FIELDS = (
    "temperature", "humidity", "wind_speed", "wind_gust", "wind_deg",
    "pressure", "rain_1h", "dew_point", "visibility_distance",
    "uv", "solar_radiation", "soil_temperature", "soil_moisture",
    "leaf_wetness", "indoor_temperature", "indoor_humidity",
    "wind_speed_avg_2m", "wind_direction_avg_2m", "wind_gust_10m",
    "rain_daily", "aq_pm25", "aq_pm10", "aq_ozone", "aq_co", "aq_no",
    "aq_no2", "aq_so2",
)

WINDY_FIELDS = (
    "temperature", "humidity", "wind_speed", "wind_deg", "wind_gust",
    "pressure", "dew_point", "uv", "rain_1h",
)
PWSWEATHER_FIELDS = WEATHER_UNDERGROUND_FIELDS
CWOP_FIELDS = (
    "temperature", "humidity", "wind_speed", "wind_gust", "wind_deg",
    "pressure", "rain_1h", "rain_24h", "rain_daily",
)

WEATHERCLOUD_FIELDS = (
    "temperature", "humidity", "pressure", "wind_speed", "wind_deg",
    "rain_daily", "rain_rate", "et_daily", "solar_radiation", "uv",
    "soil_moisture_cb", "leaf_wetness_index", "aqi", "aq_pm25", "aq_pm10",
    "aq_co", "aq_no", "aq_no2", "aq_so2", "aq_ozone", "noise",
    "power_supply", "station_battery", "dew_point", "indoor_temperature",
    "indoor_humidity",
)
