# Copyright (c) 2026 Vitaly Shpinyov
# Licensed under the MIT License. See LICENSE in the project root.
# SPDX-License-Identifier: MIT

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import httpx
import pytest

from src.proxy import (
    HttpxAuthorizedHttp,
    build_google_authorized_http,
    build_telegram_request,
    create_openai_client,
    ensure_socks_proxy_dependencies,
    normalized_socks_proxy_url,
)


def test_normalized_socks_proxy_url_empty() -> None:
    assert normalized_socks_proxy_url("") is None
    assert normalized_socks_proxy_url(None) is None


def test_normalized_socks_proxy_url_accepts_socks5(monkeypatch) -> None:
    monkeypatch.setattr("src.proxy.ensure_socks_proxy_dependencies", lambda: None)
    assert normalized_socks_proxy_url("socks5://127.0.0.1:1080") == "socks5://127.0.0.1:1080"


def test_ensure_socks_proxy_dependencies_reports_missing_socksio(monkeypatch) -> None:
    import builtins

    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "socksio":
            raise ImportError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    with pytest.raises(RuntimeError, match="pip install httpx socksio"):
        ensure_socks_proxy_dependencies()


def test_normalized_socks_proxy_url_rejects_http() -> None:
    with pytest.raises(ValueError, match="unsupported scheme"):
        normalized_socks_proxy_url("http://127.0.0.1:8080")


def test_create_openai_client_without_proxy() -> None:
    with patch("src.proxy.OpenAI") as openai_cls:
        create_openai_client("key", "")
    openai_cls.assert_called_once_with(api_key="key")


def test_create_openai_client_with_proxy() -> None:
    with patch("src.proxy.OpenAI") as openai_cls, patch(
        "src.proxy.create_httpx_client"
    ) as client_factory:
        client_instance = MagicMock()
        client_factory.return_value = client_instance
        create_openai_client("key", "socks5://127.0.0.1:1080")
    client_factory.assert_called_once_with("socks5://127.0.0.1:1080")
    openai_cls.assert_called_once_with(api_key="key", http_client=client_instance)


def test_build_telegram_request_without_proxy() -> None:
    assert build_telegram_request("") is None


def test_build_telegram_request_with_proxy() -> None:
    with patch("telegram.request.HTTPXRequest") as request_cls:
        request_cls.return_value = MagicMock()
        result = build_telegram_request("socks5://127.0.0.1:1080")
    request_cls.assert_called_once_with(proxy="socks5://127.0.0.1:1080")
    assert result is request_cls.return_value


def test_build_google_authorized_http_without_proxy() -> None:
    creds = MagicMock()
    with patch("google_auth_httplib2.AuthorizedHttp") as authorized_cls:
        authorized_cls.return_value = "google-http"
        result = build_google_authorized_http(creds, "")
    authorized_cls.assert_called_once_with(creds)
    assert result == "google-http"


def test_build_google_authorized_http_with_proxy_uses_httpx(monkeypatch) -> None:
    monkeypatch.setattr("src.proxy.ensure_socks_proxy_dependencies", lambda: None)
    creds = MagicMock()
    creds.valid = True
    creds.apply = MagicMock()

    with patch("src.proxy.create_httpx_client") as client_factory:
        client = MagicMock(spec=httpx.Client)
        client_factory.return_value = client
        http = build_google_authorized_http(creds, "socks5://127.0.0.1:1080")

    assert isinstance(http, HttpxAuthorizedHttp)
    assert http._client is client


def test_httpx_authorized_http_request_applies_credentials() -> None:
    creds = MagicMock()
    creds.valid = True
    creds.apply = MagicMock()

    response = MagicMock(spec=httpx.Response)
    response.status_code = 200
    response.reason_phrase = "OK"
    response.headers = {"content-type": "application/json"}
    response.content = b"{}"

    client = MagicMock(spec=httpx.Client)
    client.request.return_value = response

    http = HttpxAuthorizedHttp(creds, client)
    resp, content = http.request("https://example.com", method="GET")

    creds.apply.assert_called_once()
    client.request.assert_called_once()
    assert resp.status == 200
    assert content == b"{}"
