# Copyright (c) 2026 Vitaly Shpinyov
# Licensed under the MIT License. See LICENSE in the project root.
# SPDX-License-Identifier: MIT

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import urlparse

import httpx
from openai import OpenAI

logger = logging.getLogger(__name__)

_SUPPORTED_SOCKS_SCHEMES = frozenset({"socks4", "socks4a", "socks5", "socks5h"})
_SOCKS_DEPS_CHECKED = False


def ensure_socks_proxy_dependencies() -> None:
    """Checks for socksio (used by httpx for SOCKS)."""
    try:
        import socksio  # noqa: F401
    except ImportError:
        raise RuntimeError(
            "SOCKS_PROXY_URL is set, but socksio is not installed.\n"
            "Run in the activated venv: pip install httpx socksio"
        )


def normalized_socks_proxy_url(raw: str | None) -> str | None:
    global _SOCKS_DEPS_CHECKED
    url = (raw or "").strip()
    if not url:
        return None
    scheme = urlparse(url).scheme.lower()
    if scheme not in _SUPPORTED_SOCKS_SCHEMES:
        raise ValueError(
            f"SOCKS_PROXY_URL: unsupported scheme {scheme!r}. "
            f"Use one of: {', '.join(sorted(_SUPPORTED_SOCKS_SCHEMES))}."
        )
    if not _SOCKS_DEPS_CHECKED:
        ensure_socks_proxy_dependencies()
        _SOCKS_DEPS_CHECKED = True
    return url


def create_httpx_client(proxy_url: str | None) -> httpx.Client:
    socks = normalized_socks_proxy_url(proxy_url)
    if socks is None:
        return httpx.Client()
    return httpx.Client(proxy=socks)


def create_openai_client(api_key: str, proxy_url: str | None) -> OpenAI:
    socks = normalized_socks_proxy_url(proxy_url)
    if socks is None:
        return OpenAI(api_key=api_key)
    http_client = create_httpx_client(socks)
    logger.info("OpenAI client: SOCKS proxy enabled (%s).", _mask_proxy_url(socks))
    return OpenAI(api_key=api_key, http_client=http_client)


def build_telegram_request(proxy_url: str | None):
    from telegram.request import HTTPXRequest

    socks = normalized_socks_proxy_url(proxy_url)
    if socks is None:
        return None
    logger.info("Telegram bot: SOCKS proxy enabled (%s).", _mask_proxy_url(socks))
    return HTTPXRequest(proxy=socks)


class _HttpxAuthRequest:
    """Transport for google.auth.credentials.refresh via httpx."""

    def __init__(self, client: httpx.Client) -> None:
        self._client = client

    def __call__(
        self,
        url: str,
        method: str = "GET",
        body: bytes | None = None,
        headers: dict[str, str] | None = None,
        timeout: float | None = None,
        **_: Any,
    ) -> "_HttpxAuthResponse":
        response = self._client.request(
            method=method,
            url=url,
            content=body,
            headers=headers,
            timeout=timeout,
        )
        return _HttpxAuthResponse(response)


class _HttpxAuthResponse:
    def __init__(self, response: httpx.Response) -> None:
        self.status = response.status_code
        self.headers = response.headers
        self.data = response.content


class _Httplib2StyleResponse(dict[str, str]):
    """Response headers in a format compatible with googleapiclient."""

    def __init__(self, response: httpx.Response) -> None:
        super().__init__(response.headers)
        self.status = response.status_code
        self.reason = response.reason_phrase or ""


class HttpxAuthorizedHttp:
    """Google API HTTP layer on httpx (including SOCKS)."""

    def __init__(self, credentials: Any, client: httpx.Client) -> None:
        self.credentials = credentials
        self._client = client
        self._auth_request = _HttpxAuthRequest(client)

    def request(
        self,
        uri: str,
        method: str = "GET",
        body: bytes | None = None,
        headers: dict[str, str] | None = None,
        redirections: int = 1,
        connection_type: Any = None,
    ) -> tuple[_Httplib2StyleResponse, bytes]:
        _ = redirections, connection_type
        headers = dict(headers or {})
        if not self.credentials.valid:
            self.credentials.refresh(self._auth_request)
        self.credentials.apply(headers)
        response = self._client.request(method, uri, content=body, headers=headers)
        return _Httplib2StyleResponse(response), response.content


def build_google_authorized_http(credentials: Any, proxy_url: str | None) -> Any:
    socks = normalized_socks_proxy_url(proxy_url)
    if socks is None:
        from google_auth_httplib2 import AuthorizedHttp

        return AuthorizedHttp(credentials)

    client = create_httpx_client(socks)
    logger.info("Google API: SOCKS proxy enabled (%s).", _mask_proxy_url(socks))
    return HttpxAuthorizedHttp(credentials, client)


def _mask_proxy_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.username or parsed.password:
        host = parsed.hostname or ""
        port = f":{parsed.port}" if parsed.port else ""
        return f"{parsed.scheme}://***:***@{host}{port}"
    return url
