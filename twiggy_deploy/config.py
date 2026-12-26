"""Validate deployment configuration without external requests or secret output."""
import os
from urllib.parse import urlsplit


def https_url(value, name, origin=False):
    try:
        parsed = urlsplit(value)
        port = parsed.port
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username or
                parsed.password or parsed.query or parsed.fragment or
                (origin and parsed.path) or
                any(ch.isspace() or ch == "\\" for ch in value) or port == 0):
            raise ValueError
    except ValueError:
        raise RuntimeError(f"{name} must be a valid HTTPS {'origin' if origin else 'URL'}") from None
    return value


def settings():
    raw = os.getenv("PORT","8010")
    try:
        port = int(raw)
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        raise RuntimeError("PORT must be an integer from 1 to 65535") from None
    public = os.getenv("TWIGGY_PUBLIC_ORIGIN","").rstrip("/")
    if public:
        https_url(public,"TWIGGY_PUBLIC_ORIGIN",origin=True)
    mode = os.getenv("GENIE_USE_LLM","0")
    if mode not in ("0","1"):
        raise RuntimeError("GENIE_USE_LLM must be 0 or 1")
    if os.getenv("TWIGGY_CONTAINER","0") not in ("0","1"):
        raise RuntimeError("TWIGGY_CONTAINER must be 0 or 1")
    if os.getenv("WEB_CONCURRENCY","1") != "1":
        raise RuntimeError("Twiggy requires exactly one web worker")
    if mode == "1":
        if not os.getenv("GENIE_API_KEY","").strip() or not os.getenv("GENIE_MODEL","").strip():
            raise RuntimeError("Live mode requires GENIE_API_KEY and GENIE_MODEL")
        https_url(os.getenv("GENIE_CHAT_URL",""),"GENIE_CHAT_URL")
    return port, public


def bind_host():
    """Only containers need an all-interface bind; host deployments use a local proxy."""
    return "0.0.0.0" if os.getenv("TWIGGY_CONTAINER")=="1" else "127.0.0.1"
