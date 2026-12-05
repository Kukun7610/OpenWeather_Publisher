"""Async client for OpenWeather Weather Stations API 3.0."""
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
                method, self._url(path), params=params,
                timeout=aiohttp.ClientTimeout(total=25), **kwargs
            ) as response:
                body = await response.text()
                if response.status in (401, 403):
                    detail = body[:300] or "No error details returned"
                    raise OpenWeatherAuthError(
                        f"OpenWeather rejected the request (HTTP {response.status}): {detail}"
                    )
                if response.status >= 400:
                    detail = body[:500] or "No error details returned"
                    raise OpenWeatherError(
                        f"OpenWeather returned HTTP {response.status}: {detail}"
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
        """POST a JSON array; OpenWeather expects [] not a single JSON object."""
        if not isinstance(measurement, dict) or not measurement:
            raise OpenWeatherError("No valid measurement fields were supplied.")
        # Keep the same top-level JSON array proven by the direct PowerShell test.
        result = await self._request("POST", "/measurements", json=[measurement])
        return int(result.get("http_status", 200)) if isinstance(result, dict) else 200
