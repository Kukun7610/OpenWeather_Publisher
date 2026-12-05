"""Diagnostic entities for the OpenWeather publisher."""
from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.util import dt as dt_util

from .const import CONF_STATION_ID, CONF_STATION_NAME, DOMAIN


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    entities = [
        OpenWeatherStatusSensor(hass, entry),
        OpenWeatherLastUploadSensor(hass, entry),
        OpenWeatherStationIdSensor(entry),
    ]
    hass.data[DOMAIN][entry.entry_id]["entities"] = entities
    async_add_entities(entities)


class _BasePublisherSensor(SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, suffix: str) -> None:
        self.hass = hass
        self.entry = entry
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.data[CONF_STATION_NAME],
            manufacturer="MB-CAP",
            model="OpenWeather Station Publisher",
        )
        self._attr_unique_id = f"{entry.entry_id}_{suffix}"

    @property
    def runtime(self):
        return self.hass.data[DOMAIN][self.entry.entry_id]


class OpenWeatherStatusSensor(_BasePublisherSensor):
    """Expose last publishing status."""

    _attr_name = "Upload status"
    _attr_icon = "mdi:cloud-upload"

    def __init__(self, hass, entry):
        super().__init__(hass, entry, "status")

    @property
    def native_value(self):
        return self.runtime["status"]

    @property
    def extra_state_attributes(self):
        return {
            "last_error": self.runtime.get("last_error"),
            "last_http_status": self.runtime.get("last_http_status"),
            "last_attempt": self.runtime.get("last_attempt"),
            "last_measurement": self.runtime.get("last_measurement"),
            "selected_entities": self.runtime.get("selected_entities"),
            "successful_uploads": self.runtime.get("upload_count", 0),
            "failed_uploads": self.runtime.get("failure_count", 0),
        }

    async def async_update(self):
        self.async_write_ha_state()


class OpenWeatherLastUploadSensor(_BasePublisherSensor):
    """Expose the last successful upload time."""

    _attr_name = "Last successful upload"
    _attr_icon = "mdi:clock-check-outline"
    _attr_device_class = "timestamp"

    def __init__(self, hass, entry):
        super().__init__(hass, entry, "last_upload")

    @property
    def native_value(self):
        return self.runtime.get("last_upload")

    async def async_update(self):
        self.async_write_ha_state()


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
            name=entry.data[CONF_STATION_NAME],
            manufacturer="MB-CAP",
            model="OpenWeather Station Publisher",
        )
