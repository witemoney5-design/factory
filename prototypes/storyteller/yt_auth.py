"""Read-only YouTube Analytics sign-in for the learning loop (T-046). Standard library only, no paid services.

The owner does this once, on their own computer (a browser must reach 127.0.0.1 on that machine):
  1. Google Cloud Console (free): create a project, enable "YouTube Analytics API", configure the OAuth consent
     screen (External, Testing, add yourself as a test user), create an OAuth client of type "Desktop app",
     download its JSON as client_secret.json. Keep it out of the repository.
  2. python analytics.py auth client_secret.json
     A browser opens; sign in with the channel's Google account and allow read-only analytics.
The refresh token is stored at ~/.config/factory/yt-analytics-token.json (mode 600), never in the repository.
Scope requested: yt-analytics.readonly only. This cannot upload, edit, delete or publish anything.
"""
import base64, hashlib, http.server, json, os, secrets, sys, time, urllib.parse, urllib.request, webbrowser
from pathlib import Path

SCOPE = "https://www.googleapis.com/auth/yt-analytics.readonly"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
TOKEN_FILE = Path(os.environ.get("YT_TOKEN_FILE", Path.home() / ".config/factory/yt-analytics-token.json"))


def _client(path):
    c = json.loads(Path(path).read_text())
    c = c.get("installed") or c.get("web") or c
    return {"client_id": c["client_id"], "client_secret": c.get("client_secret", "")}


def auth_url(client_id, redirect, state, verifier):
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return AUTH_URL + "?" + urllib.parse.urlencode({
        "client_id": client_id, "redirect_uri": redirect, "response_type": "code", "scope": SCOPE,
        "access_type": "offline", "prompt": "consent", "state": state,
        "code_challenge": challenge, "code_challenge_method": "S256"})


def _post(url, data):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode(), headers={"Content-Type": "application/x-www-form-urlencoded"})
    return json.load(urllib.request.urlopen(req, timeout=30))


def _save(tok):
    TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(json.dumps(tok)); os.chmod(TOKEN_FILE, 0o600)


def login(client_secret_path, open_browser=True):
    cl = _client(client_secret_path)
    state, verifier = secrets.token_urlsafe(16), secrets.token_urlsafe(48)
    got = {}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(self.path).query))
            if q.get("state") == state and ("code" in q or "error" in q): got.update(q)
            self.send_response(200); self.send_header("Content-Type", "text/plain; charset=utf-8"); self.end_headers()
            self.wfile.write(("Done. You can close this tab." if "code" in got else "Sign-in did not complete.").encode())
        def log_message(self, *a): pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    redirect = f"http://127.0.0.1:{srv.server_port}"
    url = auth_url(cl["client_id"], redirect, state, verifier)
    print("Open this address, sign in with the channel's account and allow read-only analytics:\n" + url, flush=True)
    if open_browser: webbrowser.open(url)
    srv.timeout = 300
    t0 = time.time()
    while not got and time.time() - t0 < 300: srv.handle_request()
    if "code" not in got: sys.exit(f"No authorisation received ({got.get('error', 'timed out')}).")
    tok = _post(TOKEN_URL, {**cl, "code": got["code"], "code_verifier": verifier, "grant_type": "authorization_code", "redirect_uri": redirect})
    if "refresh_token" not in tok: sys.exit("Google returned no refresh token; run auth again (prompt=consent is set).")
    _save({**cl, "refresh_token": tok["refresh_token"], "access_token": tok["access_token"], "expires_at": time.time() + tok.get("expires_in", 3600) - 60, "scope": tok.get("scope")})
    print("Saved read-only analytics access to", TOKEN_FILE)


def access_token():
    """A valid access token: YT_ANALYTICS_TOKEN if set, else refreshed from the stored refresh token; None if neither."""
    if os.environ.get("YT_ANALYTICS_TOKEN"): return os.environ["YT_ANALYTICS_TOKEN"]
    if not TOKEN_FILE.exists(): return None
    t = json.loads(TOKEN_FILE.read_text())
    if t.get("access_token") and t.get("expires_at", 0) > time.time(): return t["access_token"]
    r = _post(TOKEN_URL, {"client_id": t["client_id"], "client_secret": t["client_secret"], "refresh_token": t["refresh_token"], "grant_type": "refresh_token"})
    t.update(access_token=r["access_token"], expires_at=time.time() + r.get("expires_in", 3600) - 60); _save(t)
    return t["access_token"]
