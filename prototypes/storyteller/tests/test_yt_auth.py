"""Offline test of the read-only sign-in: simulated browser and token endpoint (no network, no real account)."""
import io, json, os, sys, tempfile, threading, time, urllib.parse, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
tmp = Path(tempfile.mkdtemp()); os.environ["YT_TOKEN_FILE"] = str(tmp / "tok.json"); os.environ.pop("YT_ANALYTICS_TOKEN", None)
import yt_auth

calls = []
def fake_post(url, data):
    calls.append(data)
    if data["grant_type"] == "authorization_code":
        assert data["code"] == "CODE123" and len(data["code_verifier"]) > 40 and data["redirect_uri"].startswith("http://127.0.0.1:")
        return {"access_token": "AT1", "refresh_token": "RT1", "expires_in": 3600, "scope": yt_auth.SCOPE}
    assert data["grant_type"] == "refresh_token" and data["refresh_token"] == "RT1"
    return {"access_token": "AT2", "expires_in": 3600}
yt_auth._post = fake_post
(tmp / "cs.json").write_text(json.dumps({"installed": {"client_id": "cid.apps.googleusercontent.com", "client_secret": "s"}}))

out = io.StringIO()
yt_auth.print = lambda *a, **k: out.write(" ".join(map(str, a)) + "\n")   # capture the module's own output
th = threading.Thread(target=yt_auth.login, args=(tmp / "cs.json",), kwargs={"open_browser": False})
th.start()
for _ in range(100):
    if "https://accounts" in out.getvalue(): break
    time.sleep(0.05)
url = [l for l in out.getvalue().splitlines() if l.startswith("https://accounts")][0]
q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))
assert q["scope"] == "https://www.googleapis.com/auth/yt-analytics.readonly" and q["code_challenge_method"] == "S256" and q["access_type"] == "offline"
urllib.request.urlopen(q["redirect_uri"] + "/?" + urllib.parse.urlencode({"state": "wrong", "code": "EVIL"})).read()   # forged state is ignored
urllib.request.urlopen(q["redirect_uri"] + "/?" + urllib.parse.urlencode({"state": q["state"], "code": "CODE123"})).read()
th.join(5)
t = json.loads((tmp / "tok.json").read_text())
assert t["refresh_token"] == "RT1" and oct(os.stat(tmp / "tok.json").st_mode)[-3:] == "600"
assert yt_auth.access_token() == "AT1"                 # cached, still valid
t["expires_at"] = 0; (tmp / "tok.json").write_text(json.dumps(t))
assert yt_auth.access_token() == "AT2"                 # refreshed
print("PASS: scope read-only, PKCE, forged state ignored, token stored mode 600, refresh works")
