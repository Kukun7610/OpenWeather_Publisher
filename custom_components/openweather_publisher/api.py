"""Async clients for the supported weather publishing services."""
from __future__ import annotations

import aiohttp

from .const import (
    BASE_URL, WU_UPLOAD_URL, WINDY_API_URL, WEATHERCLOUD_API_URL,
    PWSWEATHER_API_URL, CWOP_HOST, CWOP_PORT,
)
import asyncio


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
                    raise PublisherError(f"Windy returned HTTP {response.status}: {body[:400] or 'empty response'}")
                # Windy returns a human-readable success response. A blank body
                # is not treated as proof that the observation was accepted.
                if not body:
                    raise PublisherError(f"Windy returned HTTP {response.status} with an empty response.")
                lowered = body.lower()
                if any(token in lowered for token in ("error", "invalid", "failed", "bad request")):
                    raise PublisherError(f"Windy did not confirm the upload: {body[:400]}")
                return body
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
                # Weathercloud documents an HTTP 200 transport response; the
                # actual application result is the numeric response body.
                if response.status >= 400 or body != "200":
                    raise PublisherError(
                        f"Weathercloud rejected the upload (HTTP {response.status}, "
                        f"response {body[:120] or 'empty'})."
                    )
                return body
        except (aiohttp.ClientError, TimeoutError) as err:
            raise PublisherError("Could not connect to Weathercloud (network error or timeout).") from err


class PWSWeatherClient:
    """PWSWeather uploader using its documented WU-compatible submit endpoint."""

    def __init__(self, session: aiohttp.ClientSession, station_id: str, station_key: str):
        self._session = session
        self._station_id = station_id
        self._station_key = station_key

    async def send_observation(self, observation: dict) -> str:
        data = dict(observation)
        dateutc = data.pop("dateutc", None)
        if not dateutc:
            raise PublisherError("PWSWeather observation is missing dateutc.")
        params = {
            "ID": self._station_id, "PASSWORD": self._station_key,
            "action": "updateraw", "dateutc": dateutc, "softwaretype": "OpenWeatherPublisher_1.7.2",
            **data,
        }
        try:
            async with self._session.get(
                PWSWEATHER_API_URL, params=params,
                timeout=aiohttp.ClientTimeout(total=25),
            ) as response:
                body = (await response.text()).strip()
                if response.status in (401, 403) or "invalidpasswordid" in body.lower():
                    raise PublisherAuthError("PWSWeather rejected the station ID or upload key.")
                if response.status >= 400:
                    raise PublisherError(f"PWSWeather returned HTTP {response.status}: {body[:250]}")
                if "success" not in body.lower():
                    raise PublisherError(f"PWSWeather did not confirm the upload: {body[:250] or 'empty response'}")
                return body
        except (aiohttp.ClientError, TimeoutError) as err:
            raise PublisherError("Could not connect to PWSWeather (network error or timeout).") from err


class CWOPClient:
    """CWOP APRS-IS sender for non-amateur CWOP station IDs."""

    def __init__(self, station_id: str):
        self._station_id = station_id.upper()

    async def send_packet(self, packet: str) -> str:
        writer = None
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(CWOP_HOST, CWOP_PORT), timeout=15
            )
            # APRS-IS sends a server banner before accepting the login line.
            await asyncio.wait_for(reader.readline(), timeout=10)
            login = f"user {self._station_id} pass -1 vers OpenWeatherPublisher 1.7.2\r\n"
            writer.write(login.encode("ascii"))
            await writer.drain()
            # Wait for the login response before sending a packet.
            response = await asyncio.wait_for(reader.readline(), timeout=10)
            if not response:
                raise PublisherError("CWOP APRS-IS closed the connection before login response.")
            login_response = response.decode("ascii", errors="replace").strip()
            lowered = login_response.lower()
            if any(token in lowered for token in ("invalid login", "rejected", "bad passcode", "unrecognized user")):
                raise PublisherError(f"CWOP APRS-IS rejected the login: {login_response[:250]}")
            # CWOP-assigned non-amateur IDs use passcode -1 on cwop.aprs.net.
            # Some APRS-IS servers label this as unverified; retain the server
            # response for diagnostics rather than claiming ingestion.
            writer.write((packet.rstrip("\r\n") + "\r\n").encode("ascii"))
            await writer.drain()
            return login_response or "Packet transmitted over TCP; no login text returned"
        except (OSError, asyncio.TimeoutError, UnicodeError) as err:
            raise PublisherError(f"CWOP APRS-IS connection failed: {err}") from err
        finally:
            if writer is not None:
                writer.close()
                try:
                    await writer.wait_closed()
                except (OSError, RuntimeError):
                    pass
