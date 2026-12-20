"""Minimal allow-listed HTTPS client used for build-site imports, poedb lookups and price queries."""

from __future__ import annotations

import email.utils
import http.client
import json
import time
import urllib.error
import urllib.request
import zlib
from datetime import datetime, timezone
from typing import Any, NoReturn
from urllib.parse import unquote, urlsplit

from . import __version__

USER_AGENT = f"pob-mcp/{__version__} (+https://github.com/robiral/path-of-building-mcp)"
DEFAULT_TIMEOUT = 20.0
DEFAULT_MAX_BYTES = 8 * 1024 * 1024
DEFAULT_RETRY_AFTER = 5.0
TRANSIENT_CODES = frozenset({502, 503, 504})
RETRY_DELAY = 1.0
GZIP_CHUNK = 64 * 1024

BUILD_SITE_HOSTS = frozenset(
    {
        "maxroll.gg",
        "pob.codes",
        "api.pob.codes",
        "pobb.in",
        "poe.ninja",
        "pastebin.com",
        "pastebinp.com",
        "rentry.co",
        "poedb.tw",
    }
)
POEDB_HOSTS = frozenset({"poedb.tw", "cdn.poedb.tw"})
NINJA_HOSTS = frozenset({"poe.ninja"})
TRADE_HOSTS = frozenset({"www.pathofexile.com"})
NINJA_PREFIX = "/poe1/api/economy/"
TRADE_PREFIX = "/api/trade/"
POST_PREFIX = "/api/trade/search/"


class NetError(RuntimeError):
    """Raised when a fetch is refused or fails."""


class RateLimited(NetError):
    """HTTP 429 or a local rate-limit refusal; ``retry_after`` is the advised wait in seconds."""

    def __init__(self, message: str, retry_after: float, headers: dict[str, str] | None = None):
        super().__init__(message)
        self.retry_after = retry_after
        self.headers = headers or {}


def check_url(url: str, allowed: frozenset[str], path_prefix: str | None = None) -> str:
    """Return ``url`` if it is HTTPS on an allowed host (and under ``path_prefix``), otherwise raise :class:`NetError`.

    Hosts in :data:`TRADE_HOSTS` only ever accept paths under :data:`TRADE_PREFIX`.
    """
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if parts.scheme != "https":
        raise NetError(f"Only https URLs are allowed (got {parts.scheme or 'no scheme'})")
    if parts.username or parts.password:
        raise NetError("URLs with credentials are not allowed")
    if parts.port not in (None, 443):
        raise NetError("Only the default HTTPS port is allowed")
    if host not in allowed:
        raise NetError(f"Host '{host}' is not on the allow-list: {', '.join(sorted(allowed))}")
    prefixes = [prefix for prefix in (path_prefix, TRADE_PREFIX if host in TRADE_HOSTS else None) if prefix]
    segments = unquote(parts.path).replace("\\", "/").split("/")
    for prefix in prefixes:
        if not parts.path.startswith(prefix) or ".." in segments or "." in segments:
            raise NetError(f"Path '{parts.path}' on {host} is outside {prefix}")
    return url


def _check_post(url: str) -> None:
    parts = urlsplit(url)
    if (parts.hostname or "").lower() not in TRADE_HOSTS or not parts.path.startswith(POST_PREFIX):
        raise NetError(f"POST is only allowed to https://www.pathofexile.com{POST_PREFIX}...")


class _AllowListRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, allowed: frozenset[str], path_prefix: str | None = None):
        self.allowed = allowed
        self.path_prefix = path_prefix

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401 - urllib hook
        check_url(newurl, self.allowed, self.path_prefix)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _error_detail(exc: urllib.error.HTTPError) -> str:
    try:
        error = json.loads(exc.read(4096) or b"{}").get("error") or {}
    except (ValueError, AttributeError, OSError):
        return ""
    message = error.get("message") if isinstance(error, dict) else None
    return f": {str(message)[:200]}" if message else ""


def retry_after_seconds(value: str | None) -> float:
    """Seconds to wait from a ``Retry-After`` header (delay seconds or an HTTP date); DEFAULT_RETRY_AFTER if absent."""
    text = (value or "").strip()
    if not text:
        return DEFAULT_RETRY_AFTER
    try:
        return max(0.0, float(text))
    except ValueError:
        pass
    try:
        when = email.utils.parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError):
        return DEFAULT_RETRY_AFTER
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return max(0.0, (when - datetime.now(timezone.utc)).total_seconds())


def request(
    url: str,
    allowed: frozenset[str],
    *,
    data: bytes | None = None,
    content_type: str | None = None,
    path_prefix: str | None = None,
    timeout: float = DEFAULT_TIMEOUT,
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> tuple[bytes, dict[str, str]]:
    """GET (or POST ``data``) an allow-listed URL; return the body and the response headers (lowercase keys).

    Every redirect hop must stay on the allow-list and under ``path_prefix``. POST is refused except to the
    trade search endpoint. No cookies or credentials are ever sent. HTTP 429 raises :class:`RateLimited`. A gzip
    body is decompressed with ``max_bytes`` enforced on the output; a GET that gets 502, 503 or 504 is retried once.
    """
    check_url(url, allowed, path_prefix)
    headers = {"User-Agent": USER_AGENT, "Accept": "*/*", "Accept-Encoding": "gzip"}
    if data is not None:
        _check_post(url)
        headers["Content-Type"] = content_type or "application/json"
    opener = urllib.request.build_opener(_AllowListRedirect(allowed, path_prefix))
    host = urlsplit(url).hostname
    attempts = 1 if data is not None else 2
    for attempt in range(1, attempts + 1):
        req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data is not None else "GET")
        try:
            return _open(opener, req, timeout, max_bytes, host)
        except urllib.error.HTTPError as exc:
            if exc.code in TRANSIENT_CODES and attempt < attempts:
                time.sleep(RETRY_DELAY)
                continue
            _raise_http(exc, host)
    raise NetError(f"No response from {host}")


def _open(opener: urllib.request.OpenerDirector, req: urllib.request.Request, timeout: float, max_bytes: int,
          host: str | None) -> tuple[bytes, dict[str, str]]:
    try:
        with opener.open(req, timeout=timeout) as response:
            response_headers = {key.lower(): value for key, value in response.headers.items()}
            if response_headers.get("content-encoding", "").strip().lower() == "gzip":
                body = _gunzip(response, max_bytes, host)
            else:
                body = response.read(max_bytes + 1)
    except urllib.error.HTTPError:
        raise
    except urllib.error.URLError as exc:
        raise NetError(f"Could not reach {host}: {exc.reason}") from exc
    except TimeoutError as exc:
        raise NetError(f"Timed out fetching {host}") from exc
    except (OSError, http.client.HTTPException) as exc:
        raise NetError(f"Connection to {host} failed: {exc.__class__.__name__}") from exc
    if len(body) > max_bytes:
        raise NetError(f"Response from {host} exceeds {max_bytes} bytes")
    return body, response_headers


def _gunzip(response: Any, max_bytes: int, host: str | None) -> bytes:
    """Decompress a gzip body chunk by chunk, never producing (or reading) more than ``max_bytes + 1`` bytes."""
    decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
    out, read = bytearray(), 0
    try:
        while not decoder.eof and len(out) <= max_bytes:
            chunk = response.read(GZIP_CHUNK)
            if not chunk:
                break
            read += len(chunk)
            out += decoder.decompress(chunk, max_bytes + 1 - len(out))
            if decoder.unconsumed_tail or read > max_bytes:
                raise NetError(f"Response from {host} exceeds {max_bytes} bytes")
        if not decoder.eof and len(out) <= max_bytes:
            raise NetError(f"Truncated gzip response from {host}")
    except zlib.error as exc:
        raise NetError(f"Corrupt gzip response from {host}") from exc
    return bytes(out)


def _raise_http(exc: urllib.error.HTTPError, host: str | None) -> NoReturn:
    error_headers = {key.lower(): value for key, value in (exc.headers or {}).items()}
    if exc.code == 429:
        retry_after = retry_after_seconds(error_headers.get("retry-after"))
        raise RateLimited(f"Rate limited by {host}; retry in {retry_after:.0f} s", retry_after, error_headers) from exc
    raise NetError(f"HTTP {exc.code} from {host}{_error_detail(exc)}") from exc


def fetch(
    url: str,
    allowed: frozenset[str],
    *,
    timeout: float = DEFAULT_TIMEOUT,
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> bytes:
    """GET ``url`` (and any redirects) only if every hop is HTTPS on an allowed host; cap the body size."""
    return request(url, allowed, timeout=timeout, max_bytes=max_bytes)[0]
