"""Minimal allow-listed HTTPS client used for build-site imports and poedb lookups."""

from __future__ import annotations

import urllib.error
import urllib.request
from urllib.parse import urlsplit

USER_AGENT = "pob-mcp/0.1 (+https://github.com/PathOfBuildingCommunity/PathOfBuilding)"
DEFAULT_TIMEOUT = 20.0
DEFAULT_MAX_BYTES = 8 * 1024 * 1024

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


class NetError(RuntimeError):
    """Raised when a fetch is refused or fails."""


def check_url(url: str, allowed: frozenset[str]) -> str:
    """Return ``url`` if it is HTTPS on an allowed host, otherwise raise :class:`NetError`."""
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
    return url


class _AllowListRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, allowed: frozenset[str]):
        self.allowed = allowed

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401 - urllib hook
        check_url(newurl, self.allowed)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(
    url: str,
    allowed: frozenset[str],
    *,
    timeout: float = DEFAULT_TIMEOUT,
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> bytes:
    """GET ``url`` (and any redirects) only if every hop is HTTPS on an allowed host; cap the body size."""
    check_url(url, allowed)
    opener = urllib.request.build_opener(_AllowListRedirect(allowed))
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    try:
        with opener.open(request, timeout=timeout) as response:
            body = response.read(max_bytes + 1)
    except urllib.error.HTTPError as exc:
        raise NetError(f"HTTP {exc.code} from {urlsplit(url).hostname}") from exc
    except urllib.error.URLError as exc:
        raise NetError(f"Could not reach {urlsplit(url).hostname}: {exc.reason}") from exc
    except TimeoutError as exc:
        raise NetError(f"Timed out fetching {urlsplit(url).hostname}") from exc
    if len(body) > max_bytes:
        raise NetError(f"Response from {urlsplit(url).hostname} exceeds {max_bytes} bytes")
    return body
