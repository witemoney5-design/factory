"""FACTORY owner dashboard: a mobile-first PWA served by the standard library.

  python3 -m pipelines.ops.dashboard [--host 127.0.0.1] [--port 8787] [--cookie-secure auto|always|never]
  python3 -m pipelines.ops.dashboard --print-token     # show the owner token (created if missing)
  python3 -m pipelines.ops.dashboard --rotate-token    # new token: every device is logged out

Main page: the CONTENT INBOX (manual publishing mode, CONTRACT.md). FACTORY never uploads; the owner
downloads, copies the metadata, publishes, then pastes the link and the statistics back.

Security
- Binds 127.0.0.1 by default; remote access through `tailscale serve` (HTTPS inside the tailnet, no public
  port), see infrastructure/README.md.
- One owner token in HOME/secrets/dashboard_token (mode 600) exchanged on the login page for a signed,
  HttpOnly, SameSite=Strict session cookie (Secure over HTTPS). The signing key derives from the token,
  so rotating the token logs every device out.
- CSRF token on every POST (login: double-submit cookie); failed logins rate-limited per client and
  globally; Host allow-list against DNS rebinding; strict CSP (no inline script/style); authenticated
  pages are never cached.
- Media (video, thumbnails) is served only behind auth, only for files named by a package row, and only
  from allowed directories (inbox.safe_media_path), with HTTP range support for the <video> player.
- Every number is drawn with its source (measured / verified / estimate / unavailable); a number a
  subsystem returned without common.metric is flagged "no source"; unavailable is never shown as 0.
"""
from __future__ import annotations

import argparse, base64, hashlib, hmac, html, json, os, re, secrets, sys, threading, time, traceback
import datetime as dt
from collections import deque
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlencode, urlparse

from pipelines import common
from pipelines.ops import approvals, controls, icon, inbox, notify, resources, spend, subsystems
from pipelines.ops.db import beat, init_db

STATIC = common.ROOT / "dashboard" / "static"
SESSION_DAYS = 30
MAX_BODY = 64 * 1024
LOGIN_MAX_FAILS, LOGIN_WINDOW_S, GLOBAL_MAX_FAILS = 5, 15 * 60, 20
SOURCES = ("measured", "verified", "estimate", "unavailable")
esc = html.escape


# ================================================================ token and sessions
def token_path() -> Path:
    return common.HOME / "secrets" / "dashboard_token"


def ensure_token(rotate: bool = False) -> str:
    p = token_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(p.parent, 0o700)
    if rotate or not p.exists() or not p.read_text().strip():
        tmp = p.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(secrets.token_urlsafe(32) + "\n")
        tmp.replace(p)
        common.log("dashboard", "token_rotated" if rotate else "token_created")
    os.chmod(p, 0o600)
    return p.read_text().strip()


class Auth:
    def __init__(self):
        self.reload()
        self.fails: dict[str, deque] = {}
        self.global_fails: deque = deque()
        self.lock = threading.Lock()

    def reload(self):
        self.token = ensure_token()
        self.key = hmac.new(self.token.encode(), b"factory-dashboard-session-v1", hashlib.sha256).digest()

    def _sig(self, msg: str) -> str:
        return base64.urlsafe_b64encode(hmac.new(self.key, msg.encode(), hashlib.sha256).digest()).decode().rstrip("=")

    def new_session(self) -> str:
        exp, nonce = int(time.time()) + SESSION_DAYS * 86400, secrets.token_urlsafe(16)
        return f"{exp}.{nonce}.{self._sig(f'{exp}.{nonce}')}"

    def check_session(self, value: str | None) -> str | None:
        if not value or value.count(".") != 2:
            return None
        exp, nonce, sig = value.split(".")
        if not exp.isdigit() or int(exp) < time.time() or not hmac.compare_digest(sig, self._sig(f"{exp}.{nonce}")):
            return None
        return nonce

    def csrf_for(self, nonce: str) -> str:
        return self._sig("csrf:" + nonce)[:32]

    def check_csrf(self, nonce: str, value: str) -> bool:
        return bool(value) and hmac.compare_digest(self.csrf_for(nonce), value)

    def locked(self, client: str) -> int:
        """Seconds until this client may try again (0 = allowed)."""
        now = time.time()
        with self.lock:
            q = self.fails.setdefault(client, deque())
            for d in (q, self.global_fails):
                while d and d[0] < now - LOGIN_WINDOW_S:
                    d.popleft()
            if len(q) >= LOGIN_MAX_FAILS:
                return int(q[0] + LOGIN_WINDOW_S - now) + 1
            if len(self.global_fails) >= GLOBAL_MAX_FAILS:
                return int(self.global_fails[0] + LOGIN_WINDOW_S - now) + 1
        return 0

    def try_login(self, client: str, token: str) -> bool:
        ok = hmac.compare_digest(token.strip().encode(), self.token.encode())
        with self.lock:
            if ok:
                self.fails.pop(client, None)
            else:
                self.fails.setdefault(client, deque()).append(time.time())
                self.global_fails.append(time.time())
        common.log("dashboard", "login_ok" if ok else "login_failed", level="info" if ok else "warning", client=client)
        return ok


# ================================================================ rendering helpers
def human(name: str) -> str:
    s = re.sub(r"[_\-]+", " ", str(name)).strip()
    return s[:1].upper() + s[1:]


def is_metric(v) -> bool:
    return isinstance(v, dict) and "source" in v and "value" in v and v.get("source") in SOURCES and len(v) <= 3


def fmt_value(key: str, value) -> str:
    if value is None:
        return "—"
    k = key.lower()
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, (int, float)):
        if k.endswith("bytes"):
            n = float(value)
            for unit in ("B", "KB", "MB", "GB", "TB"):
                if abs(n) < 1024 or unit == "TB":
                    return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
                n /= 1024
        if k.endswith("pct") or k.endswith("percent"):
            return f"{value:g}%"
        if "usd" in k:
            return f"${value:,.2f}"
        if isinstance(value, float):
            return f"{value:,.3g}" if abs(value) < 1000 else f"{value:,.0f}"
        return f"{value:,}"
    if isinstance(value, (list, dict)):
        s = json.dumps(value, default=str)
        return s if len(s) < 160 else s[:157] + "…"
    return str(value)


def metric_html(key: str, m: dict, show_note: bool = True, label: str | None = None) -> str:
    src = m.get("source")
    if src == "unavailable" or m.get("value") is None:
        src, val = "unavailable", "—"  # the badge says "unavailable"; never a 0
    else:
        val = label if label is not None else fmt_value(key, m.get("value"))
    note = m.get("note", "")
    out = f'<span class="m m-{src}" title="{esc(note)}"><b>{esc(val)}</b><span class="src">{src}</span></span>'
    if show_note and note:
        out += f'<span class="note">{esc(note)}</span>'
    return out


def tree_html(v, key: str = "", depth: int = 0) -> str:
    if is_metric(v):
        return metric_html(key, v)
    if isinstance(v, bool):
        return f'<span class="pill {"ok" if v else "na"}">{"yes" if v else "no"}</span>'
    if isinstance(v, (int, float)):  # returned WITHOUT common.metric: shown, but flagged
        return (f'<span class="m m-unlabelled" title="returned without common.metric"><b>{esc(fmt_value(key, v))}</b>'
                f'<span class="src">no source</span></span>')
    if v is None:
        return '<span class="dim">—</span>'
    if isinstance(v, str):
        return esc(v if len(v) < 400 else v[:400] + "…")
    if isinstance(v, dict):
        if not v:
            return '<span class="dim">none</span>'
        if depth >= 3:
            return f"<code>{esc(fmt_value(key, v))}</code>"
        rows = []
        for k, x in list(v.items())[:40]:
            if isinstance(x, dict) and x and not is_metric(x):
                rows.append(f'<div class="sub"><div class="h">{esc(human(k))}</div>{tree_html(x, k, depth + 1)}</div>')
            else:
                rows.append(f"<dt>{esc(human(k))}</dt><dd>{tree_html(x, k, depth + 1)}</dd>")
        return f'<dl class="kv">{"".join(rows)}</dl>'
    if isinstance(v, list):
        if not v:
            return '<span class="dim">none</span>'
        lis = "".join(f"<li>{tree_html(x, key, depth + 1)}</li>" for x in v[:12])
        return f'<ul class="plain">{lis}{f"<li class=dim>+{len(v) - 12} more</li>" if len(v) > 12 else ""}</ul>'
    return esc(str(v))


LEGEND = ('<div class="legend">' + "".join(
    metric_html(k, {"value": ex, "source": k}, show_note=False) for k, ex in
    (("measured", "measured here"), ("verified", "from the source"), ("estimate", "estimate"), ("unavailable", None))) + "</div>")

TABS = [("/", "▶", "Inbox"), ("/status", "⌂", "Status"), ("/approvals", "✓", "Approve"),
        ("/controls", "⚙", "Controls"), ("/activity", "≡", "Activity"), ("/incidents", "!", "Alerts")]


def page(title: str, body: str, *, path: str = "/", csrf: str = "", flash: str = "", err: bool = False,
         refresh: int = 0, badges: dict | None = None, nav: bool = True) -> bytes:
    badges = badges or {}
    tabs = "".join(
        f'<a href="{h}" class="{"on" if (h == path or (h != "/" and path.startswith(h))) else ""}">'
        f'<span class="ic" aria-hidden="true">{ic}</span>{lbl}'
        + (f'<span class="badge">{badges[h]}</span>' if badges.get(h) else "") + "</a>" for h, ic, lbl in TABS)
    stop = (f'<div class="banner stop">EMERGENCY STOP is on: nothing new starts.<small>{esc(controls.stop_reason())}</small></div>'
            if common.stopped() else "")
    fl = f'<div class="flash{" err" if err else ""}" role="status">{esc(flash)}</div>' if flash else ""
    when = dt.datetime.now(dt.timezone.utc).strftime("%d %b %H:%M UTC")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#0d1017"><meta name="color-scheme" content="dark light">
<meta name="apple-mobile-web-app-capable" content="yes"><meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="FACTORY"><meta name="referrer" content="no-referrer">
<link rel="manifest" href="/manifest.webmanifest"><link rel="icon" href="/icon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png"><link rel="stylesheet" href="/static/app.css">
<title>{esc(title)} · FACTORY</title></head>
<body{f' data-refresh="{refresh}"' if refresh else ""}>
<header class="top"><img src="/icon.svg" alt=""><h1>{esc(title)}</h1><div class="when">{when}</div></header>
{stop}{fl}{body}
{f'<nav class="tabs" aria-label="Sections">{tabs}</nav>' if nav else ""}
<script src="/static/app.js" defer></script></body></html>""".encode()


def hcsrf(csrf: str) -> str:
    return f'<input type="hidden" name="csrf" value="{esc(csrf)}">'


def copy_block(label: str, text: str, uid: str, big: bool = False) -> str:
    """Text with a Copy button (navigator.clipboard, fallback: select the text for iOS)."""
    if not text:
        return f'<div class="cp"><div class="cp-h"><span>{esc(label)}</span></div><div class="dim small">not provided by the package</div></div>'
    return (f'<div class="cp"><div class="cp-h"><span>{esc(label)}</span>'
            f'<button type="button" class="copy" data-copy="{uid}">Copy</button></div>'
            f'<div class="cp-t{" big" if big else ""}" id="{uid}">{esc(text)}</div></div>')


# ================================================================ data helpers
def tail_events(limit: int = 150, component: str | None = None, level: str | None = None) -> list[dict]:
    logdir = common.HOME / "logs"
    events = []
    for p in sorted(logdir.glob("*.jsonl")) if logdir.exists() else []:
        if component and p.stem != component:
            continue
        try:
            with open(p, "rb") as f:
                f.seek(0, 2)
                size = f.tell()
                f.seek(max(0, size - 96 * 1024))
                lines = f.read().decode(errors="ignore").splitlines()
        except OSError:
            continue
        if size > 96 * 1024:
            lines = lines[1:]  # the first line may be cut
        for line in lines[-400:]:
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if not level or e.get("level") == level:
                events.append(e)
    events.sort(key=lambda e: e.get("ts", ""), reverse=True)
    return events[:limit]


def open_incident_count() -> int:
    try:
        con = init_db()
        n = con.execute("SELECT COUNT(*) FROM ops_incidents WHERE status='open' AND severity!='info'").fetchone()[0]
        con.close()
        return n
    except Exception:
        return 0


def engine_pools() -> dict:
    try:
        from pipelines.engine import runner  # read-only use of the engine's own defaults
        return dict(runner.DEFAULT_POOL_LIMITS)
    except Exception:
        return {}


# ================================================================ pages: Content Inbox
FORMAT_BANNER = ('<div class="banner format">Visual format approval: pending owner review.'
                 '<small>The floating-cutout style is suspended for public release. <a href="/approvals">Review</a></small></div>')


def _format_banner() -> str:
    last = approvals.latest(approvals.FORMAT_ITEM["item_type"], approvals.FORMAT_ITEM["item_id"])
    if last:
        return (f'<div class="banner paused">New animated format: {esc(last["decision"])} ({esc(last["ts"][:10])}).'
                f'<small>Floating-cutout videos stay suspended for public release.</small></div>')
    return FORMAT_BANNER


def _media_url(item_id: str, platform: str, kind: str) -> str:
    return f"/media/{quote(item_id, safe='')}/{platform}/{kind}"


def inbox_item_html(it: dict, csrf: str, idx: int) -> str:
    iid = it["item_id"]
    pk = it["packages"]
    first = next((pk[p] for p in inbox.PLATFORMS if p in pk), None)
    pubs = it["publications"]
    head_pills = "".join(f'<span class="pill ok">{esc(inbox.PLATFORMS[p])} ✓</span> ' for p in pubs)
    if it["new"]:
        head_pills = '<span class="pill warn">new</span> ' + head_pills
    open_reqs = [r for r in it["requests"] if r["status"] == "open"]
    if open_reqs:
        head_pills += f'<span class="pill na">{len(open_reqs)} request{"s" if len(open_reqs) > 1 else ""} open</span>'
    title = (first or {}).get("title") or iid
    out = [f'<article class="card item" id="item-{idx}"><h3>{esc(title)}</h3>'
           f'<div class="small dim">{esc(iid)}{" · v" + esc(str(first.get("version"))) if first else ""}'
           f'{" · " + esc((first or {}).get("created") or it.get("created") or "") if (first or it.get("created")) else ""}</div>'
           f'<div class="pills">{head_pills}</div>']
    if not first:
        out.append('<p class="small">Production finished; no publishing package yet (titles, thumbnail and metadata come from '
                   'the packaging step). Ask for one below.</p>')
    else:
        vpath = inbox.safe_media_path(first.get("video_path"))
        tpath = inbox.safe_media_path(first.get("thumbnail_path"))
        vp = first["platform"]
        if vpath:
            poster = f' poster="{_media_url(iid, vp, "thumbnail")}"' if tpath else ""
            out.append(f'<video controls playsinline preload="metadata"{poster} src="{_media_url(iid, vp, "video")}"></video>')
        else:
            out.append('<div class="novideo">Video file not found in the allowed media folders.</div>')
        dl = []
        if vpath:
            dl.append(f'<a class="btn" href="{_media_url(iid, vp, "video")}?download=1" download>Download video</a>')
        if tpath:
            dl.append(f'<a class="btn" href="{_media_url(iid, vp, "thumbnail")}?download=1" download>Download thumbnail</a>')
        if dl:
            out.append(f'<div class="row">{"".join(dl)}</div>')
        # per-platform tabs (CSS-only: radio inputs)
        plats = [p for p in inbox.PLATFORMS if p in pk]
        radios, labels, panels = [], [], []
        for j, p in enumerate(plats):
            pid = f"t{idx}-{p}"
            radios.append(f'<input type="radio" class="tabr" name="tabs-{idx}" id="{pid}"{" checked" if j == 0 else ""}>')
            labels.append(f'<label for="{pid}" class="tabl tl-{j}">{esc(inbox.PLATFORMS[p])}{" ✓" if p in pubs else ""}</label>')
            panels.append(f'<div class="tabp tp-{j}">{platform_panel(it, p, pk[p], csrf, f"{idx}-{p}")}</div>')
        out.append(f'<div class="ptabs">{"".join(radios)}<div class="tabbar">{"".join(labels)}</div>{"".join(panels)}</div>')
    # owner requests
    out.append(f'<details class="reqs"><summary>Regenerate or request a revision</summary>'
               f'<form method="post" action="/inbox/request">{hcsrf(csrf)}<input type="hidden" name="item_id" value="{esc(iid)}">'
               f'<div class="row"><button name="kind" value="regenerate_package">Regenerate package</button>'
               f'<button name="kind" value="regenerate_thumbnail">Regenerate thumbnail</button></div>'
               f'<label for="rv-{idx}">What should change in the video?</label>'
               f'<textarea id="rv-{idx}" name="note" maxlength="2000" placeholder="e.g. the hook is too slow; shorten the first 3 s"></textarea>'
               f'<div class="row"><button class="primary" name="kind" value="revise_video">Request revision</button></div></form>'
               + ("".join(f'<div class="note">{esc(r["ts"][:16])} · {esc(human(r["kind"]))} · {esc(r["status"])}'
                          f'{" · " + esc(r["note"]) if r.get("note") else ""}</div>' for r in it["requests"][:5]))
               + "</details>")
    out.append("</article>")
    return "".join(out)


def platform_panel(it: dict, p: str, pkg: dict, csrf: str, uid: str) -> str:
    iid = it["item_id"]
    tags = pkg.get("hashtags") or []
    tag_text = " ".join(t if str(t).startswith("#") else f"#{t}" for t in tags)
    alts = pkg.get("title_alternatives") or []
    parts = [copy_block("Title", pkg.get("title") or "", f"ti-{uid}", big=True)]
    if alts:
        parts.append('<div class="cp"><div class="cp-h"><span>Title alternatives</span></div><ul class="plain">'
                     + "".join(f'<li class="alt"><span id="alt-{uid}-{k}">{esc(a)}</span>'
                               f'<button type="button" class="copy" data-copy="alt-{uid}-{k}">Copy</button></li>'
                               for k, a in enumerate(alts[:8])) + "</ul></div>")
    parts.append(copy_block("Description", pkg.get("description") or "", f"de-{uid}"))
    parts.append(copy_block("Hashtags", tag_text, f"ha-{uid}"))
    parts.append(copy_block("Suggested pinned comment", pkg.get("pinned_comment") or "", f"pc-{uid}"))
    rt = pkg.get("recommended_time")
    parts.append(f'<div class="cp"><div class="cp-h"><span>Recommended posting time</span></div>'
                 f'<div class="when-big">{esc(rt) if rt else "not provided"}</div>'
                 f'<div class="note">Basis: {esc(pkg.get("recommendation_basis") or "not stated")}</div></div>')
    md = pkg.get("metadata") or {}
    reminders = inbox.PLATFORM_NOTES.get(p, [])
    parts.append('<div class="cp"><div class="cp-h"><span>Platform settings and reminders</span></div>'
                 + (tree_html(md) if md else "")
                 + "".join(f'<div class="remind">⚑ {esc(r)}</div>' for r in reminders) + "</div>")
    checks = pkg.get("checks") or {}
    if checks:
        parts.append(f'<details><summary class="small dim">Package checks</summary>{tree_html(checks)}</details>')
    pub = it["publications"].get(p)
    if pub:
        parts.append(f'<div class="cp pubd"><div class="cp-h"><span>Published</span></div>'
                     f'<a href="{esc(pub["url"])}" rel="noreferrer noopener" target="_blank">{esc(pub["url"])}</a>'
                     f'<div class="note">{esc(pub["published_at"])}</div></div>')
        parts.append(stats_form(it, p, csrf, uid))
    else:
        parts.append(f'<form method="post" action="/inbox/publish" class="cp">{hcsrf(csrf)}'
                     f'<input type="hidden" name="item_id" value="{esc(iid)}"><input type="hidden" name="platform" value="{p}">'
                     f'<div class="cp-h"><span>Mark as published on {esc(inbox.PLATFORMS[p])}</span></div>'
                     f'<label for="u-{uid}">Link of the published video</label>'
                     f'<input type="url" id="u-{uid}" name="url" inputmode="url" autocapitalize="off" required '
                     f'placeholder="{"https://www.tiktok.com/@you/video/…" if p == "tiktok" else "https://youtube.com/shorts/…"}">'
                     f'<label for="pa-{uid}">Published at (blank = now)</label>'
                     f'<input type="datetime-local" id="pa-{uid}" name="published_at">'
                     f'<div class="row"><button class="ok">Mark as published</button></div></form>')
    return "".join(parts)


STAT_LABELS = [("views", "Views"), ("likes", "Likes"), ("comments", "Comments"), ("shares", "Shares"), ("saves", "Saves"),
               ("followers_gained", "Followers gained"), ("avg_view_duration_s", "Avg view duration (s)"),
               ("avg_percent_viewed", "Avg % viewed")]


def stats_form(it: dict, p: str, csrf: str, uid: str) -> str:
    rows = it["stats"].get(p) or []
    last = ""
    if rows:
        r = rows[0]
        shown = ", ".join(f"{lbl.lower()} {fmt_value(k, r[k])}" for k, lbl in STAT_LABELS if r.get(k) is not None)
        last = (f'<div class="note">Last entered {esc(r["observed_at"][:10])} (owner-entered): {esc(shown)}. '
                f'{len(rows)} entr{"ies" if len(rows) > 1 else "y"}.</div>')
    fields = "".join(f'<label for="s-{uid}-{k}">{lbl}</label><input type="text" inputmode="decimal" id="s-{uid}-{k}" name="{k}" '
                     f'placeholder="blank = unknown">' for k, lbl in STAT_LABELS)
    return (f'<details class="cp"><summary>Enter statistics</summary>{last}'
            f'<form method="post" action="/inbox/stats">{hcsrf(csrf)}<input type="hidden" name="item_id" value="{esc(it["item_id"])}">'
            f'<input type="hidden" name="platform" value="{p}"><div class="statgrid">{fields}</div>'
            f'<label for="s-{uid}-obs">Observed on (blank = now)</label><input type="date" id="s-{uid}-obs" name="observed_at">'
            f'<label for="s-{uid}-n">Note</label><input type="text" id="s-{uid}-n" name="note" maxlength="300">'
            f'<div class="row"><button class="primary">Save statistics</button></div></form></details>')


def inbox_body(csrf: str) -> str:
    data = inbox.items()
    res = inbox.reserve(data)
    ready = [i for i in data["items"] if i["ready"] and not i["publications"]]
    tiles = (f'<div class="grid">'
             f'<div class="tile"><div class="lbl">Ready to publish</div><div class="val">{metric_html("n", res["ready_items"], False)}</div></div>'
             f'<div class="tile"><div class="lbl">Reserve (days)</div><div class="val">{metric_html("d", res["days"], False)}</div>'
             f'<span class="note">target {res["target_days"]["value"]} days · '
             f'{"cadence " + fmt_value("c", res["cadence_per_day"]["value"]) + "/day" if res["cadence_per_day"]["value"] else "<a href=/controls>set cadence</a>"}</span></div></div>')
    # the cadence link above is literal markup, so it is built without user data
    head = (f'<div class="manual">Manual publishing mode: FACTORY prepares every video; you publish it. '
            f'Nothing is uploaded by FACTORY.</div>' + _format_banner() + tiles)
    if data["packages_reason"]:
        head += f'<p class="small dim">Packages: {esc(data["packages_reason"])}.</p>'
    if not data["items"]:
        body = ('<div class="card"><h3>The inbox is empty</h3><p class="small dim">Finished productions appear here with their '
                'video, thumbnail and publishing package. You will see a badge on the Inbox tab, and a notification if you '
                'turned one on in Controls.</p></div>')
    else:
        body = "".join(inbox_item_html(it, csrf, k) for k, it in enumerate(data["items"]))
    inbox.mark_opened([i["item_id"] for i in data["items"]])
    return head + body + f'<p class="small dim">{len(ready)} ready · {len(data["items"])} in the inbox.</p>'


# ================================================================ other pages
def status_body() -> str:
    st = subsystems.all_status()
    try:
        live = resources.sample(include_dirs=False)
    except Exception as e:
        live = {"error": common.metric(None, "unavailable", str(e))}
    stored = resources.latest()
    na = common.metric(None, "unavailable", "not sampled")
    tiles = [("CPU", "used_pct", (live.get("cpu") or {}).get("used_pct")),
             ("Load (1 min)", "load1", (live.get("cpu") or {}).get("load1")),
             ("RAM used", "used_pct", (live.get("memory") or {}).get("used_pct")),
             ("RAM used", "used_bytes", (live.get("memory") or {}).get("used_bytes")),
             ("Disk (HOME)", "used_pct", (live.get("disk_home") or {}).get("used_pct")),
             ("Disk free", "free_bytes", (live.get("disk_home") or {}).get("free_bytes")),
             ("HOME size", "home_bytes", stored.get("home_bytes")), ("Repo size", "repo_bytes", stored.get("repo_bytes"))]
    tiles_html = "".join(f'<div class="tile"><div class="lbl">{esc(l)}</div><div class="val">{metric_html(k, m or na)}</div></div>'
                         for l, k, m in tiles)
    cards = []
    for name in subsystems.SUBSYSTEMS:
        r = st.get(name) or subsystems.unavailable("no answer")
        avail = r.get("available", True) is not False
        pill = '<span class="pill ok">available</span>' if avail else '<span class="pill na">unavailable</span>'
        body = (tree_html({k: v for k, v in r.items() if k != "available"}) if avail
                else f'<p class="dim small">{esc(str(r.get("reason", "unavailable")))}</p>')
        cards.append(f'<div class="card{"" if avail else " muted"}"><h3>{esc(subsystems.LABELS.get(name, name))} {pill}</h3>'
                     f'<details{" open" if avail and name not in ("ops",) else ""}><summary class="small dim">details</summary>{body}</details></div>')
    try:
        from pipelines.ops import scheduler
        jl = "".join(f'<li><b>{esc(j.get("title", j["id"]))}</b><span class="note">next {esc(j.get("next", ""))} · last '
                     f'{esc(((j.get("last") or {}).get("status")) or "never")}</span></li>' for j in scheduler.overview())
    except Exception as e:
        jl = f'<li class="dim">schedule unavailable: {esc(str(e))}</li>'
    return (f'<div class="card"><h3>What the labels mean</h3>{LEGEND}</div>'
            f'<h2>Resources (this machine)</h2><div class="grid">{tiles_html}</div>'
            + "<h2>Subsystems</h2>" + "".join(cards)
            + f'<h2>Scheduled jobs</h2><div class="card"><ul class="plain">{jl}</ul></div>'
            + '<p class="small">More: <a href="/costs">costs</a> · <a href="/memory">persistent memory</a> · '
              '<a href="/api/status">raw status JSON</a> · <a href="/logout">log out</a></p>')


def approvals_body(csrf: str) -> str:
    items = approvals.queue(subsystems.all_status())
    out = ['<p class="dim small">Decisions are recorded in ops_approvals with your note.</p>']
    for it in items:
        last = it.get("latest")
        state = (f'<span class="pill {"ok" if last["decision"] == "approve" else "no" if last["decision"] == "reject" else "warn"}">'
                 f'{esc(last["decision"])}</span><span class="note">{esc(last["ts"])} {esc(last.get("note") or "")}</span>'
                 if last else '<span class="pill warn">pending owner review</span>')
        extra = ""
        if it["item_type"] == "visual_format":
            extra = ('<p class="small"><b>Old format suspended:</b> floating-cutout videos are not offered for public release, '
                     'whatever is decided here. This item records your decision on the new animated format.</p>')
        elif it.get("suspended"):
            extra = '<p class="small sev-critical">Made in the suspended floating-cutout format.</p>'
        out.append(f"""<div class="card{' warn' if it['item_type'] == 'visual_format' else ''}">
<h3>{esc(it['title'])}</h3><div class="small dim">{esc(it['item_type'])} · {esc(it['item_id'])} · {esc(it.get('source', ''))}</div>
<p class="small">{esc(it.get('detail', ''))}</p>{extra}<div>{state}</div>
<form method="post" action="/approvals">{hcsrf(csrf)}
<input type="hidden" name="item_type" value="{esc(it['item_type'])}"><input type="hidden" name="item_id" value="{esc(it['item_id'])}">
<label for="n-{esc(it['item_id'])}">Note (required for a revision)</label>
<textarea id="n-{esc(it['item_id'])}" name="note" maxlength="2000"></textarea>
<div class="row"><button class="ok" name="decision" value="approve">Approve</button>
<button name="decision" value="revise">Revise</button>
<button class="danger" name="decision" value="reject" data-confirm="Reject this item?">Reject</button></div></form></div>""")
    hist = approvals.history(30)
    if hist:
        out.append('<h2>Recent decisions</h2><div class="card"><ul class="plain">' + "".join(
            f'<li><b>{esc(h["decision"])}</b> {esc(h["item_type"])} · {esc(h["item_id"])}<span class="note">{esc(h["ts"])} '
            f'{esc(h.get("note") or "")}</span></li>' for h in hist) + "</ul></div>")
    return "".join(out)


def controls_body(csrf: str) -> str:
    s = common.settings()
    h = hcsrf(csrf)
    if common.stopped():
        stop = (f'<div class="card bad"><h3>Emergency stop is ON</h3><p class="small">{esc(controls.stop_reason())}</p>'
                f'<form method="post" action="/controls">{h}<input type="hidden" name="section" value="resume">'
                f'<button class="big ok" data-confirm="Lift the emergency stop? Scheduled jobs then catch up once.">Resume work</button></form></div>')
    else:
        stop = (f'<div class="card"><h3>Emergency stop</h3><p class="small dim">Stops every new task and scheduled job. '
                f'Running tasks finish or time out.</p><form method="post" action="/controls">{h}'
                f'<input type="hidden" name="section" value="stop"><label for="reason">Reason (optional)</label>'
                f'<input type="text" id="reason" name="reason" maxlength="300">'
                f'<div class="row"><button class="big danger" data-confirm="STOP everything now?">STOP everything</button></div></form></div>')
    cad = s.get(inbox.CADENCE_KEY)
    publishing = (f'<div class="card"><h3>Publishing (manual mode)</h3><p class="small">You publish every video yourself; '
                  f'FACTORY never uploads. The planned cadence sizes the 7-day reserve.</p>'
                  f'<form method="post" action="/controls">{h}<input type="hidden" name="section" value="cadence">'
                  f'<label for="cad">Planned cadence (videos per day)</label>'
                  f'<input type="text" inputmode="decimal" id="cad" name="cadence" value="{esc(str(cad)) if cad else ""}" placeholder="e.g. 1">'
                  f'<div class="row"><button class="primary">Save cadence</button></div></form>'
                  f'<dl class="kv"><dt>Floating-cutout style</dt><dd><span class="pill no">suspended</span></dd>'
                  f'<dt>Visual format approval</dt><dd>{_format_state()}</dd></dl></div>')
    qp = s.get("quality_profile", "standard")
    quality = (f'<div class="card"><h3>Quality profile</h3><form method="post" action="/controls">{h}'
               f'<input type="hidden" name="section" value="quality"><div class="choices">'
               + "".join(f'<label><input type="radio" name="quality_profile" value="{q}"{" checked" if q == qp else ""}>{q}</label>'
                         for q in controls.QUALITY_PROFILES)
               + '</div><div class="row"><button class="primary">Save profile</button></div></form></div>')
    defaults, over = engine_pools(), s.get("pool_overrides") or {}
    pools = sorted(set(defaults) | set(over)) or ["default", "heavy", "render"]
    pool_rows = "".join(
        f'<span>{esc(p)}<span class="note">default {esc(str(defaults.get(p, "unknown")))}</span></span>'
        f'<input type="number" min="0" max="16" inputmode="numeric" name="pool:{esc(p)}" value="{esc(str(over.get(p, "")))}" '
        f'aria-label="{esc(p)} concurrency">' for p in pools)
    conc = (f'<div class="card"><h3>Concurrency per pool</h3><p class="small dim">Empty = engine default'
            f'{"" if defaults else " (engine unavailable)"}. 0 pauses a pool.</p><form method="post" action="/controls">{h}'
            f'<input type="hidden" name="section" value="pools"><div class="pools">{pool_rows}</div>'
            f'<div class="row"><button class="primary">Save concurrency</button></div></form></div>')
    pr = "\n".join(f"{k} = {v}" for k, v in (s.get("priorities") or {}).items())
    prio = (f'<div class="card"><h3>Production priorities</h3><p class="small dim">One per line: <code>production:id = 10</code>. '
            f'Higher runs first (-100 to 100).</p><form method="post" action="/controls">{h}'
            f'<input type="hidden" name="section" value="priorities"><textarea name="priorities" aria-label="priorities">{esc(pr)}</textarea>'
            f'<div class="row"><button class="primary">Save priorities</button></div></form></div>')
    pg = set(s.get("preferred_genres") or [])
    genres = (f'<div class="card"><h3>Preferred genres</h3><form method="post" action="/controls">{h}'
              f'<input type="hidden" name="section" value="genres"><div class="choices">'
              + "".join(f'<label><input type="checkbox" name="genre" value="{esc(g)}"{" checked" if g in pg else ""}>{esc(g)}</label>'
                        for g in controls.GENRES)
              + '</div><div class="row"><button class="primary">Save genres</button></div></form></div>')
    budget = (f'<div class="card muted"><h3>Budget (owner-only)</h3><dl class="kv"><dt>Monthly limit</dt><dd>'
              f'{metric_html("budget_usd", common.metric(float(s["budget_usd_monthly"]), "verified", "settings budget_usd_monthly"))}</dd></dl>'
              f'<p class="small dim">Changed only by the owner by hand (infrastructure/README.md); software never raises it.</p></div>')
    return stop + publishing + notifications_card(csrf) + quality + conc + prio + genres + budget + (
        f'<div class="card"><h3>Sessions</h3><form method="post" action="/controls">{h}<input type="hidden" name="section" value="rotate">'
        f'<button data-confirm="Make a new token and log out every device?">Log out every device (new token)</button></form></div>')


def notifications_card(csrf: str) -> str:
    cfg = notify.config()
    st = notify.channel_state(cfg)
    h = hcsrf(csrf)
    n, s = cfg["ntfy"], cfg["smtp"]
    topic = notify.ntfy_topic()
    chk = lambda b: " checked" if b else ""
    state = "".join(f'<dt>{esc(k)}</dt><dd><span class="pill {"ok" if ok else "na"}">{esc(why)}</span></dd>' for k, (ok, why) in st.items())
    return (f'<div class="card"><h3>"New video ready" notifications</h3><p class="small dim">Off by default. The Inbox badge always works. '
            f'Messages carry only a count.</p><dl class="kv">{state}</dl>'
            f'<details><summary>ntfy</summary><form method="post" action="/controls">{h}<input type="hidden" name="section" value="ntfy">'
            f'<div class="choices"><label><input type="checkbox" name="enabled" value="1"{chk(n["enabled"])}>enabled</label></div>'
            f'<label for="ns">Server</label><input type="text" id="ns" name="server" value="{esc(n["server"])}">'
            f'<div class="choices"><label><input type="checkbox" name="third_party_approved" value="1"{chk(n["third_party_approved"])}>'
            f'I approve sending the count to ntfy.sh (third-party service)</label></div>'
            f'<p class="small">Topic: {"<code>" + esc(topic) + "</code> (subscribe to it in the ntfy app)" if topic else "none yet"}</p>'
            f'<div class="row"><button name="newtopic" value="1">New secret topic</button><button class="primary">Save ntfy</button></div></form></details>'
            f'<details><summary>Email (SMTP)</summary><form method="post" action="/controls">{h}<input type="hidden" name="section" value="smtp">'
            f'<div class="choices"><label><input type="checkbox" name="enabled" value="1"{chk(s["enabled"])}>enabled</label>'
            f'<label><input type="checkbox" name="starttls" value="1"{chk(s["starttls"])}>STARTTLS</label></div>'
            + "".join(f'<label for="sm-{k}">{lbl}</label><input type="text" id="sm-{k}" name="{k}" value="{esc(str(s[k]))}">'
                      for k, lbl in (("host", "Host"), ("port", "Port"), ("user", "User"), ("sender", "From"), ("to", "To")))
            + f'<label for="sm-pw">Password (stored in HOME/secrets, blank = keep)</label>'
              f'<input type="password" id="sm-pw" name="password" autocomplete="new-password">'
              f'<div class="row"><button class="primary">Save email</button></div></form></details>'
              f'<details><summary>Web Push</summary><p class="small dim">{esc(st["webpush"][1])}</p></details>'
              f'<form method="post" action="/controls">{h}<input type="hidden" name="section" value="notify_test">'
              f'<div class="row"><button>Send a test notification</button></div></form></div>')


def _format_state() -> str:
    last = approvals.latest(approvals.FORMAT_ITEM["item_type"], approvals.FORMAT_ITEM["item_id"])
    if not last:
        return '<span class="pill warn">pending owner review</span>'
    return f'<span class="pill {"ok" if last["decision"] == "approve" else "warn"}">{esc(last["decision"])}</span>'


def activity_body(q: dict) -> str:
    comp, lvl = (q.get("c") or [None])[0], (q.get("l") or [None])[0]
    logdir = common.HOME / "logs"
    comps = sorted(p.stem for p in logdir.glob("*.jsonl")) if logdir.exists() else []
    chips = "".join(f'<a class="btn" href="/activity?{urlencode({"c": c})}">{esc(c)}</a>' for c in comps)
    rows = []
    for e in tail_events(150, comp if comp in comps else None, lvl if lvl in ("info", "warning", "error") else None):
        ex = json.dumps({k: v for k, v in e.items() if k not in ("ts", "component", "level", "event")}, default=str)
        rows.append(f'<tr><td class="small dim">{esc(e.get("ts", "")[5:16].replace("T", " "))}</td>'
                    f'<td><b class="lvl-{esc(str(e.get("level", "info")))}">{esc(str(e.get("event", "")))}</b> '
                    f'<span class="dim small">{esc(str(e.get("component", "")))}</span>'
                    f'<span class="note">{esc(ex if len(ex) < 220 else ex[:220] + "…")}</span></td></tr>')
    table = f'<table class="ev">{"".join(rows)}</table>' if rows else '<p class="dim">No log events yet.</p>'
    return (f'<p class="small dim">Structured logs from HOME/logs, newest first. <a href="/activity">all</a> · '
            f'<a href="/activity?l=warning">warnings</a> · <a href="/activity?l=error">errors</a></p>'
            f'<div class="row wrap">{chips}</div><div class="card">{table}</div>')


def incidents_body(csrf: str) -> str:
    from pipelines.ops import watchdog
    rows = watchdog.incidents(limit=150)
    if not rows:
        return '<div class="card"><p>No incidents recorded.</p><p class="small dim">The watchdog writes them here every 5 minutes once installed.</p></div>'
    out = []
    for r in rows:
        op = r["status"] == "open"
        cls = (" bad" if r["severity"] == "critical" else " warn" if r["severity"] == "warning" else "") if op else " muted"
        btn = (f'<form method="post" action="/incidents">{hcsrf(csrf)}<input type="hidden" name="id" value="{r["id"]}">'
               f'<input type="text" name="note" placeholder="note (optional)" maxlength="300" aria-label="note">'
               f'<div class="row"><button>Mark resolved</button></div></form>') if op else ""
        out.append(f'<div class="card{cls}"><h3><span class="sev-{esc(r["severity"])}">{esc(r["severity"])}</span> '
                   f'{esc(human(r["kind"]))}: {esc(r["subject"])}</h3><p class="small">{esc(r.get("detail") or "")}</p>'
                   f'<p class="small"><b>Action:</b> {esc(r.get("action") or "")}</p>'
                   f'<div class="note">{"open" if op else "resolved " + esc(r.get("resolved") or "") + " by " + esc(r.get("resolved_by") or "")}'
                   f' · first {esc(r["opened"])} · last {esc(r["last_seen"])} · seen {r["count"]}×</div>{btn}</div>')
    return "".join(out)


def costs_body() -> str:
    summ = spend.summary()
    ledger = ("".join(f'<li><b>${r["usd"]:.2f}</b> {esc(r["provider"])} · {esc(r["purpose"])}<span class="note">{esc(r["ts"])} · '
                      f'evidence: {esc(r["evidence"])}</span></li>' for r in spend.rows(100))
              or '<li class="dim">No charges recorded. The ledger holds only real charges with evidence; nothing has been spent through FACTORY.</li>')
    biz = subsystems.one("business")
    biz_html = (tree_html({k: v for k, v in biz.items() if k != "available"}) if biz.get("available", True) is not False
                else f'<p class="dim small">{esc(str(biz.get("reason", "unavailable")))}</p>')
    return (f'<div class="card"><h3>This month ({esc(summ["month"])})</h3><dl class="kv">'
            f'<dt>Spent</dt><dd>{metric_html("spent_usd", summ["spent_month_usd"])}</dd>'
            f'<dt>Budget</dt><dd>{metric_html("budget_usd", summ["budget_month_usd"])}</dd>'
            f'<dt>Ledger rows</dt><dd>{metric_html("rows", summ["ledger_rows"])}</dd></dl></div>'
            f'<h2>Spend ledger</h2><div class="card"><ul class="plain">{ledger}</ul></div>'
            f'<h2>Business</h2><div class="card">{biz_html}</div>'
            f'<p class="small dim">Oracle Always Free hosting is $0 only inside the free allowance: see infrastructure/README.md.</p>')


def memory_body(q: dict) -> str:
    from pipelines.ops import memory
    text = (q.get("q") or [""])[0][:200]
    cat = (q.get("c") or [""])[0]
    cat = cat if cat in memory.CATEGORIES else None
    st = memory.stats()
    chips = "".join(f'<a class="btn" href="/memory?{urlencode({"c": c})}">{esc(human(c))} ({n})</a>' for c, n in st.items() if n)
    rows = memory.query(text, cat, limit=60) if (text or cat) else []
    res = "".join(f'<li>{esc(r["fact"])}<span class="note">[{esc(r["category"])}] {esc(r["evidence"])} · {esc(r["source"])} · '
                  f'{esc(r["confidence"])}</span></li>' for r in rows)
    return (f'<form method="get" action="/memory"><input type="search" name="q" value="{esc(text)}" placeholder="Search facts" aria-label="search"></form>'
            f'<div class="row wrap">{chips}</div>'
            + (f'<div class="card"><ul class="plain">{res or "<li class=dim>no matching facts</li>"}</ul></div>' if (text or cat) else "")
            + f'<p class="small dim">Empty (nothing measured yet): {esc(", ".join(human(c) for c, n in st.items() if not n))}.</p>')


# ================================================================ HTTP handler
class Handler(BaseHTTPRequestHandler):
    server_version, sys_version = "FACTORY", ""
    protocol_version = "HTTP/1.1"
    auth: Auth = None
    cookie_secure = "auto"
    allowed_hosts: set = set()

    def log_message(self, fmt, *args):
        pass

    # ---------- plumbing
    def client(self) -> str:
        peer, xff = self.client_address[0], self.headers.get("X-Forwarded-For", "")
        return xff.split(",")[0].strip()[:64] if peer in ("127.0.0.1", "::1") and xff else peer

    def https(self) -> bool:
        if self.cookie_secure != "auto":
            return self.cookie_secure == "always"
        host = (self.headers.get("Host") or "").split(":")[0]
        return self.headers.get("X-Forwarded-Proto", "") == "https" or host.endswith(".ts.net")

    def host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").lower()
        host = host[1:host.index("]")] if host.startswith("[") and "]" in host else host.rsplit(":", 1)[0] if host.count(":") == 1 else host
        return host in self.allowed_hosts or host.endswith(".ts.net")

    def cookies(self) -> SimpleCookie:
        c = SimpleCookie()
        try:
            c.load(self.headers.get("Cookie", ""))
        except Exception:
            pass
        return c

    def session(self) -> str | None:
        c = self.cookies().get("factory_session")
        return self.auth.check_session(c.value if c else None)

    def _headers(self, code: int, ctype: str, length: int, cache: str, extra: dict | None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self' data:; media-src 'self'; style-src 'self'; script-src 'self'; "
                         "form-action 'self'; frame-ancestors 'none'; base-uri 'none'; manifest-src 'self'; worker-src 'self'")
        for k, v in (extra or {}).items():
            for x in (v if isinstance(v, list) else [v]):
                self.send_header(k, x)
        self.end_headers()

    def send(self, code: int, body: bytes, ctype: str = "text/html; charset=utf-8", headers: dict | None = None,
             cache: str = "no-store"):
        self._headers(code, ctype, len(body), cache, headers)
        if self.command != "HEAD":
            self.wfile.write(body)

    def redirect(self, to: str, headers: dict | None = None):
        self.send(303, b"", headers={"Location": to, **(headers or {})})

    def cookie_header(self, name: str, value: str, max_age: int) -> str:
        parts = [f"{name}={value}", "Path=/", "HttpOnly", "SameSite=Strict", f"Max-Age={max_age}"]
        return "; ".join(parts + (["Secure"] if self.https() else []))

    def form(self) -> dict | None:
        try:
            n = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return None
        if n < 0 or n > MAX_BODY or self.headers.get("Content-Type", "").split(";")[0].strip() != "application/x-www-form-urlencoded":
            return None
        return parse_qs(self.rfile.read(n).decode(errors="replace"), keep_blank_values=True)

    def badges(self) -> dict:
        b = {}
        n = open_incident_count()
        if n:
            b["/incidents"] = n
        u = inbox.unseen_count()
        if u:
            b["/"] = u
        return b

    # ---------- media with HTTP range requests
    def send_media(self, item_id: str, platform: str, kind: str, download: bool):
        pk, _ = inbox.packages()
        pkg = (pk.get(item_id) or {}).get(platform)
        if kind not in ("video", "thumbnail") or not pkg:
            self.send(404, b"not found", "text/plain")
            return
        p = inbox.safe_media_path(pkg.get("video_path" if kind == "video" else "thumbnail_path"))
        if not p:
            common.log("dashboard", "media_refused", level="warning", item_id=item_id, platform=platform, kind=kind)
            self.send(404, b"not found", "text/plain")
            return
        size = p.stat().st_size
        ctype = inbox.MEDIA_EXT[p.suffix.lower()]
        start, end, code = 0, size - 1, 200
        rng = self.headers.get("Range")
        if rng:
            m = re.fullmatch(r"bytes=(\d*)-(\d*)", rng.strip())
            if not m or (m.group(1) == "" and m.group(2) == ""):
                self.send(416, b"", "text/plain", headers={"Content-Range": f"bytes */{size}"})
                return
            if m.group(1) == "":  # suffix range: last N bytes
                start = max(0, size - int(m.group(2)))
            else:
                start = int(m.group(1))
                end = min(int(m.group(2)), size - 1) if m.group(2) else size - 1
            if start >= size or start > end:
                self.send(416, b"", "text/plain", headers={"Content-Range": f"bytes */{size}"})
                return
            code = 206
        extra = {"Accept-Ranges": "bytes"}
        if code == 206:
            extra["Content-Range"] = f"bytes {start}-{end}/{size}"
        if download:
            safe = re.sub(r"[^A-Za-z0-9._-]+", "-", f"{item_id}-{platform}-{kind}")[:120] + p.suffix.lower()
            extra["Content-Disposition"] = f'attachment; filename="{safe}"'
        self._headers(code, ctype, end - start + 1, "private, no-store", extra)
        if self.command == "HEAD":
            return
        with open(p, "rb") as f:
            f.seek(start)
            left = end - start + 1
            while left > 0:
                chunk = f.read(min(256 * 1024, left))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    return  # the player closed the connection (normal when seeking)
                left -= len(chunk)

    # ---------- routing
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        try:
            self._get()
        except Exception as e:
            self._crash(e)

    def do_POST(self):
        try:
            self._post()
        except Exception as e:
            self._crash(e)

    def _crash(self, e: Exception):
        common.log("dashboard", "request_error", level="error", path=self.path, error=f"{type(e).__name__}: {e}",
                   tb=traceback.format_exc(limit=4))
        try:
            self.send(500, page("Error", f'<div class="card bad"><p>Something failed ({esc(type(e).__name__)}); it is in the '
                                         f'activity log.</p><a class="btn" href="/">Back</a></div>', nav=False))
        except Exception:
            pass

    def _public(self, path: str) -> bool:
        if path == "/healthz":
            self.send(200, b"ok\n", "text/plain; charset=utf-8")
        elif path == "/manifest.webmanifest":
            man = {"name": "FACTORY", "short_name": "FACTORY", "description": "FACTORY content inbox and controls",
                   "start_url": "/", "scope": "/", "display": "standalone", "orientation": "portrait",
                   "background_color": "#0d1017", "theme_color": "#0d1017",
                   "icons": [{"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"},
                             {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png"},
                             {"src": "/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
                             {"src": "/icon.svg", "sizes": "any", "type": "image/svg+xml"}]}
            self.send(200, json.dumps(man).encode(), "application/manifest+json", cache="public, max-age=86400")
        elif path == "/icon.svg":
            self.send(200, icon.svg().encode(), "image/svg+xml", cache="public, max-age=86400")
        elif path in ("/icon-192.png", "/icon-512.png", "/apple-touch-icon.png", "/icon-maskable-512.png"):
            size = {"/icon-192.png": 192, "/apple-touch-icon.png": 180}.get(path, 512)
            self.send(200, icon.png(size, opaque=path in ("/apple-touch-icon.png", "/icon-maskable-512.png")), "image/png",
                      cache="public, max-age=86400")
        elif path == "/sw.js":
            self.send(200, (STATIC / "sw.js").read_bytes(), "text/javascript; charset=utf-8", cache="no-cache",
                      headers={"Service-Worker-Allowed": "/"})
        elif path.startswith("/static/"):
            name = path[len("/static/"):]
            p = STATIC / name
            if not re.fullmatch(r"[A-Za-z0-9_-]+\.(css|js|html)", name) or not p.is_file():
                self.send(404, b"not found", "text/plain")
            else:
                ctype = {".css": "text/css", ".js": "text/javascript", ".html": "text/html"}[p.suffix] + "; charset=utf-8"
                self.send(200, p.read_bytes(), ctype, cache="no-cache")
        elif path == "/login":
            self.login_page()
        else:
            return False
        return True

    def login_page(self, msg: str = "", code: int = 200):
        pre = secrets.token_urlsafe(16)
        locked = self.auth.locked(self.client())
        if locked:
            msg, code = f"Too many failed attempts. Try again in {locked // 60 + 1} min.", 429
        body = (f'<div class="login card"><img src="/icon.svg" alt=""><h3>Owner sign-in</h3>'
                f'<p class="small dim">Paste the token from <code>~/.factory/secrets/dashboard_token</code> on the server '
                f'(<code>python3 -m pipelines.ops.dashboard --print-token</code>).</p>'
                + (f'<div class="flash err">{esc(msg)}</div>' if msg else "")
                + f'<form method="post" action="/login"><input type="hidden" name="pre" value="{pre}">'
                  f'<label for="token">Token</label><input type="password" id="token" name="token" autocomplete="current-password" '
                  f'autocapitalize="off" spellcheck="false" required><div class="row"><button class="primary big">Sign in</button></div>'
                  f'</form></div>')
        self.send(code, page("Sign in", body, nav=False), headers={"Set-Cookie": self.cookie_header("factory_pre", pre, 900)})

    def _get(self):
        if not self.host_ok():
            self.send(421, b"unknown host", "text/plain")
            return
        u = urlparse(self.path)
        path, q = u.path, parse_qs(u.query)
        if self._public(path):
            return
        nonce = self.session()
        if not nonce:
            if path.startswith("/media/") or path.startswith("/api/"):
                self.send(401, b"sign in first", "text/plain")
            else:
                self.redirect("/login")
            return
        if path.startswith("/media/"):
            parts = path.split("/")
            if len(parts) != 5:
                self.send(404, b"not found", "text/plain")
                return
            from urllib.parse import unquote
            self.send_media(unquote(parts[2]), parts[3], parts[4], download="download" in q)
            return
        csrf = self.auth.csrf_for(nonce)
        flash, err = (q.get("ok") or q.get("err") or [""])[0][:300], bool(q.get("err"))
        kw = dict(path=path, csrf=csrf, flash=flash, err=err)
        routes = {"/": ("Content Inbox", lambda: inbox_body(csrf)), "/status": ("Status", status_body),
                  "/approvals": ("Approvals", lambda: approvals_body(csrf)), "/controls": ("Controls", lambda: controls_body(csrf)),
                  "/activity": ("Agent activity", lambda: activity_body(q)), "/incidents": ("Incidents", lambda: incidents_body(csrf)),
                  "/costs": ("Costs", costs_body), "/memory": ("Memory", lambda: memory_body(q))}
        if path in routes:
            title, fn = routes[path]
            body = fn()  # build first: the inbox marks items as seen, so the badge reflects it
            self.send(200, page(title, body, refresh=120 if path == "/status" else 0, badges=self.badges(), **kw))
        elif path == "/api/status":
            self.send(200, json.dumps(subsystems.all_status(), default=str, indent=1).encode(), "application/json")
        elif path == "/logout":
            self.redirect("/login", {"Set-Cookie": self.cookie_header("factory_session", "", 0)})
        else:
            self.send(404, page("Not found", '<div class="card"><p>Nothing here.</p></div>', **kw))

    def _post(self):
        if not self.host_ok():
            self.send(421, b"unknown host", "text/plain")
            return
        path = urlparse(self.path).path
        f = self.form()
        if f is None:
            self.send(400, b"bad request", "text/plain")
            return
        g = lambda k, d="": (f.get(k) or [d])[0]
        if path == "/login":
            client = self.client()
            if self.auth.locked(client):
                self.login_page(code=429)
                return
            pre = self.cookies().get("factory_pre")
            if not pre or not g("pre") or not hmac.compare_digest(pre.value, g("pre")):
                common.log("dashboard", "login_csrf_failed", level="warning", client=client)
                self.login_page("The sign-in form expired. Try again.", code=403)
                return
            if not self.auth.try_login(client, g("token")):
                self.login_page("Wrong token.", code=401)
                return
            self.redirect("/", {"Set-Cookie": [self.cookie_header("factory_session", self.auth.new_session(), SESSION_DAYS * 86400),
                                               self.cookie_header("factory_pre", "", 0)]})
            return
        nonce = self.session()
        if not nonce:
            self.send(401, b"sign in first", "text/plain")
            return
        if not self.auth.check_csrf(nonce, g("csrf")):
            common.log("dashboard", "csrf_rejected", level="warning", path=path, client=self.client())
            self.send(403, b"CSRF check failed", "text/plain")
            return
        back = "/" if path.startswith("/inbox/") else path
        try:
            to = self._act(path, f, g)
        except (PermissionError, ValueError) as e:
            to = f"{back}?{urlencode({'err': str(e)})}"
        if to is None:
            self.send(404, b"not found", "text/plain")
        else:
            self.redirect(to)

    def _act(self, path: str, f: dict, g) -> str | None:
        """Owner actions: only an authenticated owner session reaches this, so actor is 'owner'."""
        if path == "/inbox/request":
            inbox.request(g("item_id"), g("kind"), g("note"), actor="owner")
            return "/?" + urlencode({"ok": f"Request sent: {human(g('kind'))}"})
        if path == "/inbox/publish":
            inbox.publish(g("item_id"), g("platform"), g("url"), g("published_at") or None, actor="owner")
            return "/?" + urlencode({"ok": f"Marked as published on {inbox.PLATFORMS[g('platform')]}"})
        if path == "/inbox/stats":
            inbox.add_stats(g("item_id"), g("platform"), {k: g(k) for k in inbox.STAT_INT + inbox.STAT_REAL},
                            g("observed_at") or None, g("note"), actor="owner")
            return "/?" + urlencode({"ok": "Statistics saved (owner-entered)"})
        if path == "/approvals":
            approvals.record(g("item_type"), g("item_id"), g("decision"), g("note"), actor="owner")
            return "/approvals?" + urlencode({"ok": f"Recorded: {g('decision')} {g('item_id')}"})
        if path == "/incidents":
            from pipelines.ops import watchdog
            watchdog.resolve_by_owner(int(g("id", "0") or 0), g("note")[:300])
            return "/incidents?ok=Incident+marked+resolved"
        if path != "/controls":
            return None
        sec = g("section")
        if sec == "stop":
            controls.emergency_stop(actor="owner", reason=g("reason")[:300] or "owner pressed STOP on the dashboard")
            return "/controls?ok=Emergency+stop+is+on"
        if sec == "resume":
            controls.resume(actor="owner")
            return "/controls?ok=Work+resumed"
        if sec == "cadence":
            controls.apply({inbox.CADENCE_KEY: g("cadence")}, actor="owner")
            return "/controls?ok=Cadence+saved"
        if sec == "quality":
            controls.apply({"quality_profile": g("quality_profile")}, actor="owner")
            return "/controls?ok=Quality+profile+saved"
        if sec == "pools":
            over = {k[5:]: v[0].strip() for k, v in f.items() if k.startswith("pool:") and v and v[0].strip()}
            controls.apply({"pool_overrides": over}, actor="owner")
            return "/controls?ok=Concurrency+saved"
        if sec == "priorities":
            pr = {}
            for line in g("priorities").splitlines():
                if line.strip():
                    k, sep, v = line.partition("=")
                    if not sep:
                        raise ValueError(f"line {line.strip()!r} needs 'item = number'")
                    pr[k.strip()] = v.strip()
            controls.apply({"priorities": pr}, actor="owner")
            return "/controls?ok=Priorities+saved"
        if sec == "genres":
            controls.apply({"preferred_genres": [x for x in f.get("genre", []) if x in controls.GENRES]}, actor="owner")
            return "/controls?ok=Genres+saved"
        if sec == "ntfy":
            if g("newtopic"):
                notify.new_ntfy_topic()
            notify.save_config({"ntfy": {"enabled": g("enabled") == "1", "server": g("server").strip() or "https://ntfy.sh",
                                         "third_party_approved": g("third_party_approved") == "1"}}, actor="owner")
            return "/controls?ok=ntfy+settings+saved"
        if sec == "smtp":
            try:
                port = int(g("port") or 587)
            except ValueError:
                raise ValueError("port must be a number")
            notify.save_config({"smtp": {"enabled": g("enabled") == "1", "starttls": g("starttls") == "1", "host": g("host").strip(),
                                         "port": port, "user": g("user").strip(), "sender": g("sender").strip(),
                                         "to": g("to").strip()}}, actor="owner")
            if g("password"):
                notify.set_secret("smtp_password", g("password"))
            return "/controls?ok=Email+settings+saved"
        if sec == "notify_test":
            res = notify.send("FACTORY test", "Notifications work.")
            return "/controls?" + urlencode({"ok": "Test: " + ", ".join(f"{k} {v}" for k, v in res.items())})
        if sec == "rotate":
            ensure_token(rotate=True)
            self.auth.reload()
            return "/login"
        return None


def make_server(host: str = "127.0.0.1", port: int = 8787, cookie_secure: str = "auto") -> ThreadingHTTPServer:
    init_db().close()
    allowed = {"127.0.0.1", "localhost", "::1", host.lower()}
    allowed |= {h.strip().lower() for h in os.environ.get("FACTORY_DASHBOARD_HOSTS", "").split(",") if h.strip()}
    handler = type("BoundHandler", (Handler,), {"auth": Auth(), "cookie_secure": cookie_secure, "allowed_hosts": allowed})
    srv = ThreadingHTTPServer((host, port), handler)
    srv.daemon_threads = True
    return srv


def _heartbeat_loop(stop: threading.Event):
    while not stop.is_set():
        try:
            beat("dashboard")
        except Exception:
            pass
        stop.wait(60)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pipelines.ops.dashboard")
    ap.add_argument("--host", default=os.environ.get("FACTORY_DASHBOARD_HOST", "127.0.0.1"))
    ap.add_argument("--port", type=int, default=int(os.environ.get("FACTORY_DASHBOARD_PORT", "8787")))
    ap.add_argument("--cookie-secure", choices=["auto", "always", "never"], default="auto")
    ap.add_argument("--print-token", action="store_true")
    ap.add_argument("--rotate-token", action="store_true")
    a = ap.parse_args(argv)
    if a.print_token or a.rotate_token:
        print(ensure_token(rotate=a.rotate_token))
        return
    if a.host not in ("127.0.0.1", "localhost", "::1"):
        print(f"warning: binding {a.host}; prefer 127.0.0.1 behind `tailscale serve`", file=sys.stderr)
    srv = make_server(a.host, a.port, a.cookie_secure)
    stop = threading.Event()
    threading.Thread(target=_heartbeat_loop, args=(stop,), daemon=True).start()
    common.log("dashboard", "started", host=a.host, port=a.port)
    print(f"FACTORY dashboard on http://{a.host}:{a.port}  (token file: {token_path()})", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        srv.server_close()
        common.log("dashboard", "stopped")


if __name__ == "__main__":
    main()
