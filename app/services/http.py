"""Shared HTTP helpers for provider clients."""

from __future__ import annotations

import logging

import requests

log = logging.getLogger(__name__)

SESSION = requests.Session()
SESSION.headers.update(
    {"User-Agent": "WdAlsirMovies/1.0 (+https://github.com/rolexdesign/wdalsir-movies)"}
)


class ProviderError(Exception):
    """Raised when an upstream provider fails or is not configured."""

    def __init__(self, provider: str, message: str, status: int = 502, code: str = "provider_error"):
        super().__init__(message)
        self.provider = provider
        self.message = message
        self.status = status
        self.code = code

    def as_dict(self) -> dict:
        return {"error": self.code, "provider": self.provider, "message": self.message}


def request_json(method: str, url: str, provider: str, timeout: float = 12, **kwargs):
    """Perform a request and return decoded JSON, translating failures into ProviderError."""
    try:
        response = SESSION.request(method, url, timeout=timeout, **kwargs)
    except requests.Timeout as exc:
        raise ProviderError(provider, f"{provider} timed out", status=504) from exc
    except requests.RequestException as exc:
        raise ProviderError(provider, f"{provider} is unreachable") from exc

    if response.status_code == 401 or response.status_code == 403:
        raise ProviderError(provider, f"{provider} rejected the API credentials", status=502, code="provider_auth")
    if response.status_code == 404:
        raise ProviderError(provider, "not found upstream", status=404, code="not_found")
    if response.status_code == 429:
        raise ProviderError(provider, f"{provider} rate limit reached", status=429, code="rate_limited")
    if response.status_code >= 400:
        log.warning("%s returned %s: %s", provider, response.status_code, response.text[:200])
        raise ProviderError(provider, f"{provider} returned HTTP {response.status_code}")

    try:
        return response.json()
    except ValueError as exc:
        raise ProviderError(provider, f"{provider} returned a non-JSON response") from exc
