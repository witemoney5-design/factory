"""HTTP plumbing for every research connector: on-disk cache, per-host rate limit, backoff, polite User-Agent.

- Cache: FACTORY_HOME/cache/research/<sha256(url+body)>.json, keyed by URL (and POST body), with a TTL.
- Rate limit: at most one request per second per host (MIN_INTERVAL).
- 429/5xx and network errors: retried with backoff; after that `Unavailable` is raised. Connectors never fail the
  pipeline: `safe()` turns that into {"status": "unavailable", "reason": ...}.
- Requests carry no personal data: only the fixed User-Agent and the query itself.
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from pipelines import common

USER_AGENT = "FACTORY-research/0.1 (open-source story research)"
MIN_INTERVAL = 1.0           # seconds between requests to one host
DEFAULT_TTL = 7 * 86400      # seconds
RETRIES = 3
TIMEOUT = 60

_sleep = time.sleep          # tests replace these two
_clock = time.monotonic
_last: dict[str, float] = {}
_lock = threading.Lock()
_host_locks: dict[str, threading.Lock] = {}
stats = {"network": 0, "cache_hits": 0}


class Unavailable(Exception):
    """The source cannot be used right now (rate limited, blocked, offline, needs API access)."""


def _http(url: str, data: bytes | None, headers: dict) -> tuple[int, str]:
    """One raw request. Returns (status, body text). Replaced in tests."""
    req = urllib.request.Request(url, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace") if e.fp else ""
        e.retry_after = e.headers.get("Retry-After") if e.headers else None
        return e.code, body
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise Unavailable(f"network error: {e}") from e


def _cache_path(key: str) -> Path:
    return common.HOME / "cache" / "research" / (hashlib.sha256(key.encode()).hexdigest() + ".json")


def _wait(host: str) -> None:
    with _lock:
        hl = _host_locks.setdefault(host, threading.Lock())
    with hl:                              # serialise per host, hosts run in parallel
        gap = MIN_INTERVAL - (_clock() - _last.get(host, -1e9))
        if gap > 0:
            _sleep(gap)
        _last[host] = _clock()


def build_url(url: str, params: dict | None) -> str:
    if not params:
        return url
    return url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params, doseq=True)


def get(url: str, params: dict | None = None, *, data: dict | None = None, headers: dict | None = None,
        ttl: int = DEFAULT_TTL, accept: str = "application/json") -> str:
    """Body text of a GET (or form POST when `data` is given), from cache when fresh. Raises Unavailable."""
    full = build_url(url, params)
    body = urllib.parse.urlencode(data).encode() if data else None
    key = full + ("\n" + body.decode() if body else "")
    cp = _cache_path(key)
    if cp.exists():
        try:
            c = json.loads(cp.read_text())
            if time.time() - c["fetched"] < ttl:
                stats["cache_hits"] += 1
                return c["body"]
        except (ValueError, KeyError, OSError):
            pass
    hdrs = {"User-Agent": USER_AGENT, "Accept": accept, **(headers or {})}
    if body:
        hdrs["Content-Type"] = "application/x-www-form-urlencoded"
    host = urllib.parse.urlparse(full).netloc
    last = "no attempt"
    for attempt in range(RETRIES):
        _wait(host)
        stats["network"] += 1
        try:
            status, text = _http(full, body, hdrs)
        except Unavailable as e:
            last = str(e)
        else:
            if status == 200:
                cp.parent.mkdir(parents=True, exist_ok=True)
                cp.write_text(json.dumps({"url": full, "fetched": time.time(), "status": status, "body": text}))
                return text
            last = f"HTTP {status}"
            if status in (400, 401, 403, 404):
                if status in (401, 403):
                    raise Unavailable(f"{host}: HTTP {status} (blocked or needs access)")
                raise Unavailable(f"{host}: HTTP {status}")
        if attempt < RETRIES - 1:
            _sleep(min(30, 2 ** (attempt + 1)))
    common.log("research", "source_unavailable", level="warning", host=host, reason=last)
    raise Unavailable(f"{host}: {last}")


def get_json(url: str, params: dict | None = None, **kw):
    try:
        return json.loads(get(url, params, **kw))
    except ValueError as e:
        raise Unavailable(f"invalid JSON from {url}: {e}") from e


def safe(fn, *a, **kw) -> dict:
    """Run a connector call; never raises. {"status": "ok", "items": [...]} or {"status": "unavailable", "reason": ..., "items": []}."""
    try:
        return {"status": "ok", "items": fn(*a, **kw)}
    except Unavailable as e:
        return {"status": "unavailable", "reason": str(e), "items": []}
