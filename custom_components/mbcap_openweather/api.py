"""Small async client for OpenWeather Weather Stations API 3.0."""
from __future__ import annotations

import aiohttp

from .const import BASE_URL


class OpenWeatherError(Exception):
    """Base API error."""


class OpenWeatherAuthError(OpenWeatherError):
    """Authentication or API entitlement error."""


class OpenWeatherClient:
    """OpenWeather Weather Stations API client."""

    def __init__(self, session: aiohttp.ClientSession, api_key: str) -> None:
        self._session = session
        self._api_key = api_key

    def _url(self, path: str) -> str:
        return f"{BASE_URL}{path}"

    async def _request(self, method: str, path: str, **kwargs):
        params = dict(kwargs.pop("params", {}))
        params["appid"] = self._api_key
        try:
            async with self._session.request(
                method, self._url(path), params=params, timeout=aiohttp.ClientTimeout(total=20), **kwargs
            ) as response:
                body = await response.text()
                if response.status in (401, 403):
                    raise OpenWeatherAuthError(
                        "OpenWeather rejected the key or this account does not have Weather Stations API access."
                    )
                if response.status >= 400:
                    # Do not include request URL: it contains the secret API key.
                    raise OpenWeatherError(f"OpenWeather returned HTTP {response.status}: {body[:400]}")
                if not body:
                    return None
                try:
                    return await response.json(content_type=None)
                except (ValueError, aiohttp.ContentTypeError) as err:
                    raise OpenWeatherError("OpenWeather returned an unreadable response.") from err
        except (aiohttp.ClientError, TimeoutError) as err:
            raise OpenWeatherError("Could not connect to OpenWeather (network error or timeout).") from err

    async def get_stations(self):
        return await self._request("GET", "/stations")

    async def create_station(self, station: dict):
        return await self._request("POST", "/stations", json=station, headers={"Content-Type": "application/json"})

    async def send_measurement(self, measurement: dict) -> None:
        await self._request(
            "POST", "/measurements", json=[measurement], headers={"Content-Type": "application/json"}
        )
