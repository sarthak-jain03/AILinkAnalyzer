from __future__ import annotations

import asyncio
import ipaddress
import socket
from urllib.parse import urlsplit, urlunsplit

from app.utils.errors import InvalidURLError, URLNotAllowedError, WebsiteFetchError

ALLOWED_SCHEMES = {"http", "https"}
BLOCKED_HOSTS = {"localhost", "metadata.google.internal", "metadata"}
BLOCKED_SUFFIXES = (".localhost", ".local", ".internal", ".lan")



def normalize_url(raw: str) -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise InvalidURLError("URL must be a non-empty string.")
    url = raw.strip()
    if len(url) > 2048:
        raise InvalidURLError("URL is too long.")
    if any(ch.isspace() for ch in url):
        raise InvalidURLError("URL must not contain whitespace.")
    if "://" not in url:
        url = "https://" + url

    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError as exc:
        raise InvalidURLError(f"Malformed URL: {exc}") from exc

    scheme = parts.scheme.lower()
    if scheme not in ALLOWED_SCHEMES:
        raise InvalidURLError("Only http:// and https:// URLs are supported.")
    if parts.username or parts.password:
        raise URLNotAllowedError("URLs with embedded credentials are not allowed.")

    host = (parts.hostname or "").rstrip(".").lower()
    if not host:
        raise InvalidURLError("URL has no hostname.")
    if port not in {None, 80, 443}:
        raise URLNotAllowedError("Only the default ports 80 and 443 are allowed.")

    netloc = host
    if port:
        netloc += f":{port}"
    return urlunsplit((scheme, netloc, parts.path or "/", parts.query, ""))


def is_public_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        return is_public_ip(str(ip.ipv4_mapped))
    return bool(ip.is_global and not ip.is_multicast and not ip.is_reserved
                and not ip.is_loopback and not ip.is_link_local and not ip.is_private)


def check_hostname(host: str) -> None:
    host = host.lower()
    try:
        ip = ipaddress.ip_address(host)
        if not is_public_ip(str(ip)):
            raise URLNotAllowedError("Private or internal IP addresses are not allowed.")
        return
    except ValueError:
        pass

    if host in BLOCKED_HOSTS or host.endswith(BLOCKED_SUFFIXES):
        raise URLNotAllowedError("Internal hostnames are not allowed.")
    if "." not in host:
        raise URLNotAllowedError("Single-label hostnames are not allowed.")


async def resolve_public_ips(host: str) -> list[str]:
    try:
        ip = ipaddress.ip_address(host)
        if not is_public_ip(str(ip)):
            raise URLNotAllowedError("Private IP address.")
        return [str(ip)]
    except ValueError:
        pass

    loop = asyncio.get_running_loop()
    try:
        infos = await asyncio.wait_for(
            loop.getaddrinfo(host, None, type=socket.SOCK_STREAM), timeout=5
        )
    except (socket.gaierror, asyncio.TimeoutError, OSError) as exc:
        raise WebsiteFetchError(f"Could not resolve hostname '{host}'.",
                                code="DNS_RESOLUTION_FAILED") from exc

    ips = sorted({info[4][0] for info in infos})
    if not ips:
        raise URLNotAllowedError("Hostname did not resolve to any address.")
    for ip in ips:
        if not is_public_ip(ip):
            raise URLNotAllowedError("The hostname resolves to a private network address.")
    return ips


async def validate_url(raw: str) -> str:
    url = normalize_url(raw)
    host = urlsplit(url).hostname or ""
    check_hostname(host)
    await resolve_public_ips(host)
    return url
