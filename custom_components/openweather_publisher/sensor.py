"""Diagnostic entities for OpenWeather Publisher."""
from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.device_registry import DeviceInfo

from .const import CONF_STATION_ID, CONF_STATION_NAME, DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    """Create diagnostic sensors for each enabled publisher."""
    entry_runtime = hass.data.get(DOMAIN, {}).get(entry.entry_id, {})
    platform_states = entry_runtime.get("platforms", {})
    entities = []

    for publisher_platform in platform_states:
        entities.extend((
            PublisherStatusSensor(entry, publisher_platform),
            PublisherLastUploadSensor(entry, publisher_platform),
        ))

    if "openweather" in platform_states and entry.data.get(CONF_STATION_ID):
        entities.append(OpenWeatherStationIdSensor(entry))

    entry_runtime["entities"] = entities
    async_add_entities(entities)


class _BasePublisherSensor(SensorEntity):
    """Common diagnostic entity behavior."""

    _attr_has_entity_name = True

    def __init__(self, entry, publisher_platform: str, suffix: str):
        self.entry = entry
        # Do not assign self.hass or self.platform: Home Assistant owns both.
        self._publisher_platform = publisher_platform
        if publisher_platform == "openweather":
            # Preserve the original v1.4.1 diagnostic unique IDs.
            self._attr_unique_id = f"{entry.entry_id}_{suffix}"
        else:
            self._attr_unique_id = f"{entry.entry_id}_{publisher_platform}_{suffix}"

        station_name = entry.data.get(CONF_STATION_NAME, entry.title)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=station_name or "Weather Publisher",
            manufacturer="MB-CAP",
            model="OpenWeather Publisher",
        )

    @property
    def runtime(self):
        """Return the platform runtime without assuming setup timing."""
        domain_data = self.hass.data.get(DOMAIN, {})
        entry_runtime = domain_data.get(self.entry.entry_id, {})
        return entry_runtime.get("platforms", {}).get(self._publisher_platform, {})


class PublisherStatusSensor(_BasePublisherSensor):
    """Expose last publishing status."""

    _attr_icon = "mdi:cloud-upload"

    def __init__(self, entry, publisher_platform):
        super().__init__(entry, publisher_platform, "status")
        labels = {"openweather": "OpenWeather", "weatherunderground": "Weather Underground",
                  "windy": "Windy Stations", "weathercloud": "Weathercloud",
                  "pwsweather": "PWSWeather", "cwop": "CWOP"}
        self._attr_name = ("Upload status" if publisher_platform == "openweather"
                           else f"{labels.get(publisher_platform, publisher_platform)} upload status")

    @property
    def native_value(self):
        return self.runtime.get("status", "Initializing")

    @property
    def extra_state_attributes(self):
        runtime = self.runtime
        return {
            "last_error": runtime.get("last_error"),
            "last_http_status": runtime.get("last_http_status"),
            "last_attempt": runtime.get("last_attempt"),
            "last_upload": runtime.get("last_upload"),
            "last_response": runtime.get("last_response"),
            "last_measurement": runtime.get("last_measurement", {}),
            "selected_entities": runtime.get("selected_entities", {}),
            "successful_uploads": runtime.get("upload_count", 0),
            "failed_uploads": runtime.get("failure_count", 0),
        }


class PublisherLastUploadSensor(_BasePublisherSensor):
    """Expose last successful upload timestamp."""

    _attr_icon = "mdi:clock-check-outline"
    _attr_device_class = "timestamp"

    def __init__(self, entry, publisher_platform):
        super().__init__(entry, publisher_platform, "last_upload")
        labels = {"openweather": "OpenWeather", "weatherunderground": "Weather Underground",
                  "windy": "Windy Stations", "weathercloud": "Weathercloud",
                  "pwsweather": "PWSWeather", "cwop": "CWOP"}
        self._attr_name = ("Last successful upload" if publisher_platform == "openweather"
                           else "Last packet transmission" if publisher_platform == "cwop"
                           else f"{labels.get(publisher_platform, publisher_platform)} last successful upload")

    @property
    def native_value(self):
        return self.runtime.get("last_upload")


class OpenWeatherStationIdSensor(SensorEntity):
    """Expose OpenWeather station identifier."""

    _attr_has_entity_name = True
    _attr_name = "Station ID"
    _attr_icon = "mdi:identifier"

    def __init__(self, entry):
        self._attr_unique_id = f"{entry.entry_id}_station_id"
        self._attr_native_value = entry.data[CONF_STATION_ID]
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.data.get(CONF_STATION_NAME, entry.title),
            manufacturer="MB-CAP",
            model="OpenWeather Publisher",
        )
