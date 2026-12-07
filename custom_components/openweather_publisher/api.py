"""Async clients for OpenWeather and Weather Underground."""
from __future__ import annotations

import aiohttp

from .const import BASE_URL, WU_UPLOAD_URL, WINDY_API_URL, WEATHERCLOUD_API_URL


class PublisherError(Exception):
    """Base publishing error."""


class PublisherAuthError(PublisherError):
    """Authentication or account access error."""


class OpenWeatherError(PublisherError):
    """OpenWeather API error."""


class OpenWeatherAuthError(OpenWeatherError):
    """OpenWeather authentication or entitlement error."""


class OpenWeatherClient:
    """OpenWeather Weather Stations API 3.0 client."""

    def __init__(self, session: aiohttp.ClientSession, api_key: str) -> None:
        self._session = session
        self._api_key = api_key

    async def _request(self, method: str, path: str, **kwargs):
        params = dict(kwargs.pop("params", {}))
        params["appid"] = self._api_key
        try:
            async with self._session.request(
                method, f"{BASE_URL}{path}", params=params,
                timeout=aiohttp.ClientTimeout(total=25), **kwargs
            ) as response:
                body = await response.text()
                if response.status in (401, 403):
                    raise OpenWeatherAuthError(
                        f"OpenWeather rejected the request (HTTP {response.status}): {body[:250]}"
                    )
                if response.status >= 400:
                    raise OpenWeatherError(
                        f"OpenWeather returned HTTP {response.status}: {body[:400]}"
                    )
                if not body:
                    return {"http_status": response.status}
                try:
                    return await response.json(content_type=None)
                except (ValueError, aiohttp.ContentTypeError):
                    return {"http_status": response.status, "response": body[:500]}
        except (aiohttp.ClientError, TimeoutError) as err:
            raise OpenWeatherError(
                "Could not connect to OpenWeather (network error or timeout)."
            ) from err

    async def get_stations(self):
        return await self._request("GET", "/stations")

    async def create_station(self, station: dict):
        return await self._request("POST", "/stations", json=station)

    async def send_measurement(self, measurement: dict) -> int:
        """Send a single measurement as the API's expected JSON array."""
        if not isinstance(measurement, dict) or not measurement:
            raise OpenWeatherError("No valid measurement fields were supplied.")
        result = await self._request("POST", "/measurements", json=[measurement])
        return int(result.get("http_status", 200)) if isinstance(result, dict) else 200


class WeatherUndergroundClient:
    """Weather Underground Personal Weather Station upload client."""

    def __init__(self, session: aiohttp.ClientSession, station_id: str, station_key: str):
        self._session = session
        self._station_id = station_id
        self._station_key = station_key

    async def send_observation(self, observation: dict) -> str:
        data = dict(observation)
        dateutc = data.pop("dateutc", None)
        if not dateutc:
            raise PublisherError("Weather Underground observation is missing dateutc.")
        params = {
            "ID": self._station_id,
            "PASSWORD": self._station_key,
            "action": "updateraw",
            "dateutc": dateutc,
            **data,
        }
        try:
            async with self._session.get(
                WU_UPLOAD_URL, params=params,
                timeout=aiohttp.ClientTimeout(total=25),
            ) as response:
                body = (await response.text()).strip()
                if response.status in (401, 403):
                    raise PublisherAuthError(
                        f"Weather Underground rejected the credentials (HTTP {response.status})."
                    )
                if response.status >= 400:
                    raise PublisherError(
                        f"Weather Underground returned HTTP {response.status}: {body[:250]}"
                    )
                lowered = body.lower()
                if "success" not in lowered:
                    if "invalidpasswordid" in lowered or "invalid password" in lowered:
                        raise PublisherAuthError(
                            "Weather Underground rejected the PWS Station ID or Station Key."
                        )
                    raise PublisherError(
                        "Weather Underground did not confirm the upload: "
                        f"{body[:250] or 'empty response'}"
                    )
                return body
        except (aiohttp.ClientError, TimeoutError) as err:
            raise PublisherError(
                "Could not connect to Weather Underground (network error or timeout)."
            ) from err


class WindyClient:
    """Windy Stations API v2 observation uploader."""

    def __init__(self, session: aiohttp.ClientSession, station_id: str, password: str):
        self._session = session
        self._station_id = station_id
        self._password = password

    async def send_observation(self, observation: dict) -> str:
        params = {"id": self._station_id, **observation}
        try:
            async with self._session.get(
                WINDY_API_URL, params=params,
                headers={"Authorization": f"Bearer {self._password}"},
                timeout=aiohttp.ClientTimeout(total=25),
            ) as response:
                body = (await response.text()).strip()
                if response.status in (401, 403):
                    raise PublisherAuthError("Windy rejected the station password.")
                if response.status >= 400:
                    raise PublisherError(f"Windy returned HTTP {response.status}: {body[:250]}")
                return body or f"HTTP {response.status}"
        except (aiohttp.ClientError, TimeoutError) as err:
            raise PublisherError("Could not connect to Windy Stations (network error or timeout).") from err


class WeathercloudClient:
    """Weathercloud API v1.0 uploader."""

    def __init__(self, session: aiohttp.ClientSession, wid: str, key: str):
        self._session = session
        self._wid = wid
        self._key = key

    async def send_observation(self, observation: dict) -> str:
        params = {"wid": self._wid, "key": self._key, **observation}
        try:
            async with self._session.get(
                WEATHERCLOUD_API_URL, params=params,
                timeout=aiohttp.ClientTimeout(total=25),
            ) as response:
                body = (await response.text()).strip()
                if response.status in (401, 403) or body == "401":
                    raise PublisherAuthError("Weathercloud rejected the WID or device key.")
                if response.status >= 400 or body not in ("200", ""):
                    raise PublisherError(f"Weathercloud rejected the upload (HTTP {response.status}, response {body[:120] or 'empty'}).")
                return body or f"HTTP {response.status}"
        except (aiohttp.ClientError, TimeoutError) as err:
            raise PublisherError("Could not connect to Weathercloud (network error or timeout).") from err
