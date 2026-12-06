"""Client-side dependency helpers."""

from collections.abc import Mapping


def _merge_forwardable_http_headers(configured: Mapping[str, str]) -> dict[str, str]:
    """Combine forwardable ambient headers with a transport's configured headers.

    Configured headers take precedence. Header names are case-insensitive, so a
    configured `Authorization` replaces the forwarded `authorization` instead of
    being sent alongside it.
    """
    configured_names = {name.lower() for name in configured}
    forwarded = {
        name: value
        for name, value in _get_forwardable_http_headers().items()
        if name.lower() not in configured_names
    }
    return forwarded | dict(configured)


def _get_forwardable_http_headers() -> dict[str, str]:
    """Return ambient headers safe to copy onto a new MCP connection.

    MCP transport and routing headers describe one HTTP hop and must be
    regenerated for the new connection. `Last-Event-ID` likewise belongs to
    the inbound connection's event stream. Other headers, including
    authorization and custom proxy headers, are preserved.

    One exception: when this server authenticated the inbound request, the
    `Authorization` header carries the token issued for *this* server, and
    the MCP spec (2026-07-28, access-token privilege restriction) says a
    server "MUST NOT pass through the token it received from the MCP
    client". It is stripped here so it never reaches the upstream server.
    A proxy without authentication configured still forwards the header
    exactly as before.
    """
    headers = {
        name: value
        for name, value in get_http_headers(include={"authorization"}).items()
        if not name.startswith("mcp-") and name != "last-event-id"
    }
    if "authorization" in headers and _current_request_is_authenticated():
        headers.pop("authorization")
    return headers


def _current_request_is_authenticated() -> bool:
    """Whether the ambient request was authenticated by this server.

    The standalone client package has no server request context. When the full
    FastMCP package is installed, delegate to its request-aware implementation.
    """
    try:
        from fastmcp.server.dependencies import get_access_token
    except ImportError:
        return False
    try:
        return get_access_token() is not None
    except TypeError:
        # The SDK returned an access token of an unexpected type; fall back
        # to the previous behavior of forwarding the header.
        return False


def get_http_headers(
    include_all: bool = False,
    include: set[str] | None = None,
) -> dict[str, str]:
    """Return HTTP headers from an ambient server request, when available.

    The standalone client package has no server request context. When the full
    FastMCP package is installed, delegate to its request-aware implementation.
    """
    try:
        from fastmcp.server.dependencies import (
            get_http_headers as get_server_http_headers,
        )
    except ImportError:
        return {}

    return get_server_http_headers(include_all=include_all, include=include)
