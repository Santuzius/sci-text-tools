"""arXiv API terms-of-use enforcement and fail-fast patches for arxiv-mcp-server.

CPython's `site` module imports this automatically at interpreter start-up, before the server runs. Two unrelated jobs live here:

1. Enforce arXiv's stated rate limit (https://info.arxiv.org/help/api/tou.html): "make no more than one request every three seconds, and limit requests to a single connection at a time". Upstream has a 3 s limiter but several code paths bypass it — see `_install_request_gate`.
2. Trim upstream's retry budget so a degraded arXiv API fails in seconds with an actionable status instead of stalling the agent for two minutes — see `_patch_search`.

Everything is best-effort. If upstream renames a constant or a library changes shape, the affected patch silently does nothing rather than breaking the server.
"""

import importlib.abc
import importlib.util
import os
import sys
import threading
import time

_TARGET = "arxiv_mcp_server.tools.search"
_MIN_INTERVAL = float(os.environ.get("ARXIV_MIN_INTERVAL", "3"))
_MAX_RETRIES = int(os.environ.get("ARXIV_MAX_RETRIES", "2"))
_MAX_BACKOFF = float(os.environ.get("ARXIV_MAX_BACKOFF_SECONDS", "8"))
_HTTP_TIMEOUT = float(os.environ.get("ARXIV_HTTP_TIMEOUT", "20"))


class _RequestGate:
    """Space requests to one host family at least `min_interval` apart, process-wide.

    Callers reserve the next free slot rather than sleeping a computed delay, so two requests that arrive at the same moment queue up 3 s apart instead of both waiting 3 s and then firing together. The lock is held only long enough to claim a slot, never across the request itself, so a slow download cannot wedge the gate.
    """

    def __init__(self, min_interval):
        self.min_interval = min_interval
        self._lock = threading.Lock()
        self._next_free = 0.0

    def reserve(self):
        """Claim the next slot and return how many seconds to wait before using it."""
        with self._lock:
            now = time.monotonic()
            start = max(now, self._next_free)
            self._next_free = start + self.min_interval
            return start - now


_GATE = _RequestGate(_MIN_INTERVAL)


def _is_arxiv(url):
    """True for arxiv.org and any subdomain of it, given an httpx.URL or a plain URL string."""
    from urllib.parse import urlsplit

    try:
        host = url.host if hasattr(url, "host") else urlsplit(str(url)).hostname
    except Exception:
        return False
    host = str(host or "").lower()
    return host == "arxiv.org" or host.endswith(".arxiv.org")


def _install_request_gate():
    """Route every outbound arXiv request through the shared gate.

    Upstream's `ARXIV_RATE_LIMITER` gates whole operations, and misses three things: retries inside `_rate_limited_get` happen after the gate is entered, so a jittered backoff can re-send barely a second later; `download._fetch_html_content` calls `httpx.get` directly; and `resources/papers.py` drives the `arxiv` package with no gate at all. The `arxiv` package keeps its own 3 s clock, which is not shared with the httpx paths, so a search followed by a metadata lookup can still land inside the window.

    Gating the HTTP transports instead makes the limit structural: there is no code path, present or future, that reaches arXiv without passing through here. Semantic Scholar is untouched, since the TOU is arXiv's alone.

    This enforces the spacing half of the TOU. The "single connection at a time" half comes from upstream's operation-level lock, which is already held across each download and search; serialising at this layer too would mean holding a lock across streamed response bodies, which is how downloads deadlock.
    """
    _gate_httpx()
    _gate_requests()


def _gate_httpx():
    import httpx

    # `_send_single_request` is the per-hop funnel, so redirects are counted individually. `send` is the public fallback if upstream httpx ever drops the private name; it counts a redirect chain as one request.
    for cls, is_async in ((httpx.Client, False), (httpx.AsyncClient, True)):
        name = "_send_single_request" if hasattr(cls, "_send_single_request") else "send"
        original = getattr(cls, name)

        if is_async:
            def make(original=original):
                async def gated(self, request, *args, **kwargs):
                    if _is_arxiv(request.url):
                        import asyncio

                        delay = _GATE.reserve()
                        if delay > 0:
                            await asyncio.sleep(delay)
                    return await original(self, request, *args, **kwargs)

                return gated
        else:
            def make(original=original):
                def gated(self, request, *args, **kwargs):
                    if _is_arxiv(request.url):
                        delay = _GATE.reserve()
                        if delay > 0:
                            time.sleep(delay)
                    return original(self, request, *args, **kwargs)

                return gated

        setattr(cls, name, make())


def _gate_requests():
    """Gate the `arxiv` package, which uses requests rather than httpx.

    `Session.send` is re-entered for each redirect hop by `resolve_redirects`, so hops are counted individually here too.
    """
    import requests

    original = requests.Session.send

    def gated(self, request, **kwargs):
        if _is_arxiv(getattr(request, "url", "")):
            delay = _GATE.reserve()
            if delay > 0:
                time.sleep(delay)
        return original(self, request, **kwargs)

    requests.Session.send = gated


def _clamp_httpx_timeout():
    """Cap the plain-numeric timeouts the arXiv query paths pass to httpx.

    `search`, `get_abstract` and `export_citations` all construct `httpx.AsyncClient(timeout=30.0)`. PDF streaming in `download` passes a composed `httpx.Timeout` object instead, so restricting this to int/float leaves large downloads alone.
    """
    import httpx

    original = httpx.AsyncClient.__init__

    def patched(self, *args, **kwargs):
        timeout = kwargs.get("timeout")
        if isinstance(timeout, (int, float)) and timeout > _HTTP_TIMEOUT:
            kwargs["timeout"] = _HTTP_TIMEOUT
        return original(self, *args, **kwargs)

    httpx.AsyncClient.__init__ = patched


def _reclassify_timeouts(module):
    """Report repeated arXiv timeouts as `rate_limited` rather than a bare tool error.

    Upstream raises `RuntimeError("arXiv request timed out after retry")` when the API accepts the connection but never answers — exactly what a degraded export API does between bursts of "Rate exceeded.". That reaches the agent as `isError: true` with no guidance, so it reads as a transient glitch worth retrying. `ArxivRateLimitError` instead produces upstream's soft `{"status": "rate_limited", "retry_after_seconds": ...}` payload, which says plainly that the service is unavailable and for how long.

    `get_abstract`, `download` and `export_citations` do `from .search import _rate_limited_get`, and they import after this runs, so rebinding the name here covers them too.
    """
    error = getattr(module, "ArxivRateLimitError", None)
    original = getattr(module, "_rate_limited_get", None)
    if error is None or original is None:
        return

    async def wrapped(client, url):
        try:
            return await original(client, url)
        except error:
            raise
        except RuntimeError as exc:
            if "timed out" not in str(exc):
                raise
            raise error(
                "arXiv is not answering API requests (repeated timeouts). The export API is degraded, not this server; retrying will not help right now.",
                status_code=504,
                retry_after_seconds=300.0,
            ) from exc

    module._rate_limited_get = wrapped


def _patch_search(module):
    for name, value in (("_MAX_RETRIES", _MAX_RETRIES), ("_MAX_BACKOFF_SECONDS", _MAX_BACKOFF)):
        if hasattr(module, name):
            setattr(module, name, value)
    _reclassify_timeouts(module)


class _PatchOnImport(importlib.abc.MetaPathFinder):
    """Patch `arxiv_mcp_server.tools.search` the moment it finishes executing.

    A finder is used rather than patching from here directly, because importing the server package during interpreter start-up would run it before its own dependencies are set up.
    """

    def find_spec(self, name, path=None, target=None):
        if name != _TARGET:
            return None
        sys.meta_path.remove(self)
        try:
            spec = importlib.util.find_spec(name)
        except Exception:
            return None
        finally:
            if self not in sys.meta_path:
                sys.meta_path.insert(0, self)
        if spec is None or spec.loader is None:
            return None
        sys.meta_path.remove(self)
        exec_module = spec.loader.exec_module

        def wrapped(module):
            exec_module(module)
            try:
                _patch_search(module)
            except Exception:
                pass

        spec.loader.exec_module = wrapped
        return spec


for _step in (_install_request_gate, _clamp_httpx_timeout):
    try:
        _step()
    except Exception:
        pass

try:
    sys.meta_path.insert(0, _PatchOnImport())
except Exception:
    pass
