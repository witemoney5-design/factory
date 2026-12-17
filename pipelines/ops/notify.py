"""'New video ready' notifications: pluggable channels, all OFF by default, configured by the owner.

Channels (CONTRACT.md: nothing goes to a third-party service without the owner's approval):
- ntfy: POST to an ntfy server. A self-hosted server, or ntfy.sh with a random secret topic; ntfy.sh is a
  third-party service, so it needs `third_party_approved` ticked by the owner.
- smtp: email through SMTP settings the owner provides (password in HOME/secrets/smtp_password).
- webpush: browser Web Push to the installed PWA. Needs VAPID signing (ECDSA P-256), which the standard
  library lacks; the channel reports itself unavailable unless the optional `pywebpush` package is installed.
  (Known gap: the subscription flow in the PWA is not built yet.)
The inbox badge works without any channel. Messages carry only a count, never titles or links.

Config (non-secret) in HOME/control/notify.json; secrets in HOME/secrets/ (mode 600).
CLI: python3 -m pipelines.ops.notify check | test
"""
from __future__ import annotations

import argparse, json, os, secrets, smtplib, ssl, urllib.request
from email.message import EmailMessage
from urllib.parse import urlparse

from pipelines import common
from pipelines.ops.db import init_db

DEFAULTS = {
    "ntfy": {"enabled": False, "server": "https://ntfy.sh", "third_party_approved": False},
    "smtp": {"enabled": False, "host": "", "port": 587, "user": "", "sender": "", "to": "", "starttls": True},
    "webpush": {"enabled": False},
}
THIRD_PARTY_NTFY = {"ntfy.sh"}


def config() -> dict:
    p = common.path("control", "notify.json")
    cfg = json.loads(json.dumps(DEFAULTS))
    if p.exists():
        try:
            for k, v in json.loads(p.read_text()).items():
                if k in cfg and isinstance(v, dict):
                    cfg[k].update(v)
        except ValueError:
            common.log("notify", "config_unreadable", level="error")
    return cfg


def save_config(cfg: dict, *, actor: str) -> dict:
    if actor != "owner":
        raise PermissionError("only the owner configures notifications")
    clean = config()
    for k in DEFAULTS:
        if k in cfg:
            clean[k].update({kk: vv for kk, vv in cfg[k].items() if kk in DEFAULTS[k]})
    srv = urlparse(clean["ntfy"]["server"])
    if srv.scheme != "https" and srv.hostname not in ("localhost", "127.0.0.1"):
        raise ValueError("the ntfy server must use https://")
    p = common.path("control", "notify.json")
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(clean, indent=1))
    tmp.replace(p)
    common.log("notify", "config_saved", actor=actor, enabled=[k for k, v in clean.items() if v.get("enabled")])
    return clean


def _secret(name: str) -> str | None:
    p = common.HOME / "secrets" / name
    try:
        return p.read_text().strip() or None
    except OSError:
        return None


def set_secret(name: str, value: str) -> None:
    d = common.HOME / "secrets"
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    p = d / name
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(value.strip() + "\n")
    os.chmod(p, 0o600)


def new_ntfy_topic() -> str:
    topic = "factory-" + secrets.token_urlsafe(18).replace("_", "x").replace("-", "y")
    set_secret("ntfy_topic", topic)
    return topic


def ntfy_topic() -> str | None:
    return _secret("ntfy_topic")


def channel_state(cfg: dict | None = None) -> dict:
    """{channel: (usable, reason)} for the dashboard."""
    cfg = cfg or config()
    out = {}
    n = cfg["ntfy"]
    host = urlparse(n["server"]).hostname or ""
    if not n["enabled"]:
        out["ntfy"] = (False, "off")
    elif host in THIRD_PARTY_NTFY and not n["third_party_approved"]:
        out["ntfy"] = (False, f"{host} is a third-party service: tick the approval first")
    elif not ntfy_topic():
        out["ntfy"] = (False, "no topic: generate one")
    else:
        out["ntfy"] = (True, f"on ({host})")
    s = cfg["smtp"]
    if not s["enabled"]:
        out["smtp"] = (False, "off")
    elif not (s["host"] and s["to"] and s["sender"]):
        out["smtp"] = (False, "host, sender and recipient are required")
    else:
        out["smtp"] = (True, f"on ({s['host']})")
    if not cfg["webpush"]["enabled"]:
        out["webpush"] = (False, "off")
    else:
        try:
            import pywebpush  # noqa: F401  optional dependency, not part of the core
            out["webpush"] = (False, "pywebpush installed but the PWA subscription flow is not built yet")
        except ImportError:
            out["webpush"] = (False, "unavailable: needs the optional pywebpush package (ECDSA signing)")
    return out


def _send_ntfy(cfg: dict, title: str, body: str) -> None:
    url = cfg["ntfy"]["server"].rstrip("/") + "/" + ntfy_topic()
    req = urllib.request.Request(url, data=body.encode(), method="POST",
                                 headers={"Title": title, "Tags": "clapper", "Priority": "default"})
    tok = _secret("ntfy_token")
    if tok:
        req.add_header("Authorization", f"Bearer {tok}")
    with urllib.request.urlopen(req, timeout=10) as r:
        if r.status >= 300:
            raise RuntimeError(f"ntfy answered {r.status}")


def _send_smtp(cfg: dict, title: str, body: str) -> None:
    s = cfg["smtp"]
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = title, s["sender"], s["to"]
    msg.set_content(body)
    with smtplib.SMTP(s["host"], int(s["port"]), timeout=15) as c:
        if s.get("starttls", True):
            c.starttls(context=ssl.create_default_context())
        pw = _secret("smtp_password")
        if s.get("user") and pw:
            c.login(s["user"], pw)
        c.send_message(msg)


SENDERS = {"ntfy": _send_ntfy, "smtp": _send_smtp}


def send(title: str, body: str) -> dict:
    cfg = config()
    results = {}
    for ch, (ok, why) in channel_state(cfg).items():
        if not ok:
            results[ch] = f"skipped: {why}"
            continue
        try:
            SENDERS[ch](cfg, title, body)
            results[ch] = "sent"
        except Exception as e:
            results[ch] = f"failed: {type(e).__name__}: {e}"
            common.log("notify", "send_failed", level="warning", channel=ch, error=str(e)[:300])
    common.log("notify", "send", results=results)
    return results


def check_and_notify() -> dict:
    """Notify once about inbox items that became ready since the last check (called by the watchdog)."""
    from pipelines.ops import inbox
    data = inbox.items()  # also records first_seen for new items
    ready = {i["item_id"] for i in data["items"] if i["ready"] and not i["publications"]}
    con = init_db()
    pending = [r["item_id"] for r in con.execute("SELECT item_id FROM ops_inbox_events WHERE notified IS NULL") if r["item_id"] in ready]
    res = {"new_ready": len(pending)}
    if pending:
        n = len(pending)
        res["channels"] = send("FACTORY: new video ready" if n == 1 else f"FACTORY: {n} new videos ready",
                               f"{n} finished video{'s' if n > 1 else ''} waiting in your Content Inbox.")
        t = common.now()
        con.executemany("UPDATE ops_inbox_events SET notified=? WHERE item_id=?", [(t, i) for i in pending])
    con.close()
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pipelines.ops.notify")
    ap.add_argument("cmd", choices=["check", "test", "state"])
    a = ap.parse_args(argv)
    if a.cmd == "check":
        print(json.dumps(check_and_notify(), indent=1))
    elif a.cmd == "test":
        print(json.dumps(send("FACTORY test", "Notifications work."), indent=1))
    else:
        print(json.dumps(channel_state(), indent=1))


if __name__ == "__main__":
    main()
