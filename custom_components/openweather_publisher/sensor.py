"""Diagnostic entities for independent weather publishing platforms."""
from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.device_registry import DeviceInfo

from .const import CONF_STATION_NAME, DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    entities = []
    runtime = hass.data[DOMAIN][entry.entry_id]
    for platform in runtime["platforms"]:
        entities.extend([
            PublisherStatusSensor(hass, entry, platform),
            PublisherLastUploadSensor(hass, entry, platform),
        ])
    if "openweather" in runtime["platforms"] and entry.data.get("station_id"):
        entities.append(OpenWeatherStationIdSensor(entry))
    runtime["entities"] = entities
    async_add_entities(entities)


class _BasePublisherSensor(SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, hass, entry, platform, suffix):
        self.hass = hass
        self.entry = entry
        self.platform = platform
        # Preserve v1.4.x entity IDs for the existing OpenWeather diagnostics.
        if platform == "openweather":
            self._attr_unique_id = f"{entry.entry_id}_{suffix}"
        else:
            self._attr_unique_id = f"{entry.entry_id}_{platform}_{suffix}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title or "Weather Publisher",
            manufacturer="OpenWeather Publisher",
            model="Multi-platform Weather Publisher",
        )

    @property
    def runtime(self):
        return self.hass.data[DOMAIN][self.entry.entry_id]["platforms"][self.platform]


class PublisherStatusSensor(_BasePublisherSensor):
    _attr_icon = "mdi:cloud-upload"

    def __init__(self, hass, entry, platform):
        super().__init__(hass, entry, platform, "status")
        self._attr_name = f"{platform.replace('_', ' ').title()} upload status"

    @property
    def native_value(self):
        return self.runtime.get("status")

    @property
    def extra_state_attributes(self):
        return {
            "last_error": self.runtime.get("last_error"),
            "last_http_status": self.runtime.get("last_http_status"),
            "last_attempt": self.runtime.get("last_attempt"),
            "last_upload": self.runtime.get("last_upload"),
            "last_measurement": self.runtime.get("last_measurement"),
            "selected_entities": self.runtime.get("selected_entities"),
            "successful_uploads": self.runtime.get("upload_count", 0),
            "failed_uploads": self.runtime.get("failure_count", 0),
        }


class PublisherLastUploadSensor(_BasePublisherSensor):
    _attr_icon = "mdi:clock-check-outline"
    _attr_device_class = "timestamp"

    def __init__(self, hass, entry, platform):
        super().__init__(hass, entry, platform, "last_upload")
        self._attr_name = f"{platform.replace('_', ' ').title()} last successful upload"

    @property
    def native_value(self):
        return self.runtime.get("last_upload")


class OpenWeatherStationIdSensor(SensorEntity):
    """Expose the OpenWeather station identifier."""

    _attr_has_entity_name = True
    _attr_name = "Station ID"
    _attr_icon = "mdi:identifier"

    def __init__(self, entry):
        self._attr_unique_id = f"{entry.entry_id}_station_id"
        self._attr_native_value = entry.data["station_id"]
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title or "Weather Publisher",
            manufacturer="OpenWeather Publisher",
            model="Multi-platform Weather Publisher",
        )
