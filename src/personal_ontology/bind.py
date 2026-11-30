"""Loopback guard for the local MCP server."""

from __future__ import annotations


class BindAddressError(ValueError):
    """Raised when a requested bind address is not allowed."""


_LOOPBACK = {"127.0.0.1", "::1", "localhost"}
_WILDCARD = {"0.0.0.0", "::", ""}


def check_bind(host: str, *, allow_remote: bool) -> str:
    """Return the host to bind, or raise BindAddressError.

    The default is loopback only. ``--allow-remote`` may name one specific
    interface. Wildcard addresses are refused even then, so a forgotten flag
    cannot publish the graph on every interface.
    """
    raw = (host or "").strip()
    lowered = raw.lower()
    if lowered == "localhost":
        return "127.0.0.1"
    if lowered in {"127.0.0.1", "::1"}:
        return lowered
    if lowered in _WILDCARD or lowered in _LOOPBACK:
        # Empty string and wildcards fall through to the refusal below.
        pass
    if not allow_remote:
        raise BindAddressError(
            f"Refusing to bind {raw or '(empty)'}. "
            "The MCP server listens on 127.0.0.1 only. "
            "Pass --allow-remote with a specific address if you intend to "
            "expose it on a trusted interface. Do not publish this graph."
        )
    if lowered in _WILDCARD:
        raise BindAddressError(
            f"Refusing to bind {raw or '(empty)'}. "
            "Wildcard addresses stay closed even with --allow-remote. "
            "Pass one specific interface address."
        )
    return raw
