"""Audience analytics and learning loop (plain Python + SQLite; no paid services).

Joins each published video to the story tags the compiler wrote (genre, structure, hook type, ending type,
visual style, format), stores audience numbers, and learns which choices hold attention.

Data in (nothing is invented; with no data every command says so):
  link VIDEO_ID build/<story>/analytics-tags.json      after the owner publishes a video
  ingest-csv FILE                                      YouTube Studio "Table data.csv" export (Advanced mode)
  auth CLIENT_SECRET.json                              one-time read-only sign-in by the owner (yt_auth.py, T-046)
  ingest-api VIDEO_ID [START END]                      YouTube Analytics API v2 for one video
  sync                                                 ingest-api for every linked video, then report (for a daily schedule)
  ingest-retention VIDEO_ID FILE                       audience-retention CSV: ratio,watch_ratio
Learning out:
  report                     per dimension: n, mean score, 90% interval, with source and dates
  plan N                     next N videos: Thompson sampling per dimension, exploration floor per genre
Score per video (weights editable): 0.5 average percentage viewed + 0.3 retention at 3 s + 0.2 engagement rate (scaled).
"""
import csv, json, math, random, sqlite3, sys, datetime
from pathlib import Path

import os
DB = Path(os.environ.get("LOTUS_ANALYTICS_DB", Path(__file__).parent / "analytics.db"))
DIMS = ["genre", "structure", "hook_type", "ending_type", "visual_style", "format"]
W = {"avg_view_pct": 0.5, "retention_3s": 0.3, "engagement": 0.2}
MIN_N = 3           # videos per arm before an arm's mean is trusted
EXPLORE = 0.30      # share of each plan reserved for the least-tested genres: Lotus stays multi-genre
GENRES = ["horror", "scifi", "dark-fantasy", "mystery", "emotional", "myth-history", "philosophical", "comedy-adventure", "series"]


def db():
    c = sqlite3.connect(DB)
    c.executescript("""
    create table if not exists videos(video_id text primary key, story_id text, tags text, linked_at text);
    create table if not exists metrics(video_id text, source text, period text, views int, avg_view_s real, avg_view_pct real,
        likes int, comments int, shares int, subs int, impressions int, ctr real, fetched_at text, primary key(video_id, source, period));
    create table if not exists retention(video_id text, ratio real, watch real, primary key(video_id, ratio));""")
    return c


def num(x):
    if x in (None, ""): return None
    x = str(x).replace(",", "").replace("%", "").strip()
    if ":" in x:  # 0:41 or 1:02:03
        s = 0
        for p in x.split(":"): s = s * 60 + float(p)
        return s
    try: return float(x)
    except ValueError: return None


def ingest_csv(path):
    # Column names as YouTube Studio exports them (Reported; tolerant matching, extra columns ignored)
    col = {"video_id": ["Content", "Video"], "views": ["Views"], "avg_view_s": ["Average view duration"],
           "avg_view_pct": ["Average percentage viewed (%)", "Average percentage viewed"], "likes": ["Likes"], "comments": ["Comments added", "Comments"],
           "shares": ["Shares"], "subs": ["Subscribers gained", "Subscribers"], "impressions": ["Impressions"], "ctr": ["Impressions click-through rate (%)"]}
    c, n = db(), 0
    now = datetime.datetime.utcnow().isoformat(timespec="seconds")
    for row in csv.DictReader(open(path, encoding="utf-8-sig")):
        get = lambda k: next((row[h] for h in col[k] if h in row), None)
        vid = get("video_id")
        if not vid or vid == "Total": continue
        v = {k: num(get(k)) for k in col if k != "video_id"}
        c.execute("insert or replace into metrics values(?,?,?,?,?,?,?,?,?,?,?,?,?)", (vid, "studio-csv", Path(path).name, v["views"], v["avg_view_s"],
                  None if v["avg_view_pct"] is None else v["avg_view_pct"] / 100, v["likes"], v["comments"], v["shares"], v["subs"], v["impressions"], v["ctr"], now))
        n += 1
    c.commit(); print(f"ingested {n} rows from {path}")


def ingest_api(video_id, start=None, end=None):
    """YouTube Analytics API v2 reports.query. Assumption: untested here (needs the owner's OAuth token in
    YT_ANALYTICS_TOKEN, scope yt-analytics.readonly). Metric names per Google's documentation (Reported)."""
    import os, urllib.request, urllib.parse
    from yt_auth import access_token
    tok = access_token()
    if not tok: sys.exit("No YouTube Analytics access yet. The owner runs 'python analytics.py auth client_secret.json' once (task T-046).")
    start = start or "2026-01-01"; end = end or datetime.date.today().isoformat()
    def q(**p):
        url = "https://youtubeanalytics.googleapis.com/v2/reports?" + urllib.parse.urlencode({"ids": "channel==MINE", "startDate": start, "endDate": end, "filters": f"video=={video_id}", **p})
        return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization": f"Bearer {tok}"})))
    r = q(metrics="views,averageViewDuration,averageViewPercentage,likes,comments,shares,subscribersGained")
    if r.get("rows"):
        v = r["rows"][0]
        c = db(); c.execute("insert or replace into metrics values(?,?,?,?,?,?,?,?,?,?,?,?,?)", (video_id, "yt-api", f"{start}..{end}", v[0], v[1], v[2] / 100, v[3], v[4], v[5], v[6], None, None, datetime.datetime.utcnow().isoformat(timespec="seconds")))
        ret = q(dimensions="elapsedVideoTimeRatio", metrics="audienceWatchRatio")
        for ratio, watch in ret.get("rows", []):
            c.execute("insert or replace into retention values(?,?,?)", (video_id, ratio, watch))
        c.commit(); print("ingested", video_id)
    else:
        print("no rows for", video_id)


def video_scores():
    c = db()
    out = []
    for vid, tags in c.execute("select video_id, tags from videos"):
        tags = json.loads(tags)
        m = c.execute("select views, avg_view_pct, likes, comments, shares, avg_view_s, period, source from metrics where video_id=? order by fetched_at desc limit 1", (vid,)).fetchone()
        if not m or not m[0]: continue
        views, pct, likes, comments, shares, avg_s, period, source = m
        dur = tags.get("est_duration_s") or 60
        ret = c.execute("select ratio, watch from retention where video_id=? order by ratio", (vid,)).fetchall()
        r3 = None
        if ret:
            target = 3 / dur
            r3 = min(ret, key=lambda r: abs(r[0] - target))[1]
        eng = ((likes or 0) + (comments or 0) + (shares or 0)) / views
        parts = {"avg_view_pct": pct, "retention_3s": None if r3 is None else min(1.0, r3), "engagement": min(1.0, eng * 10)}
        have = {k: v for k, v in parts.items() if v is not None}
        if not have: continue
        score = sum(W[k] * v for k, v in have.items()) / sum(W[k] for k in have)
        out.append({"video_id": vid, "score": score, "views": views, "parts": parts, "tags": tags, "period": period, "source": source})
    return out


def arms(scores, dim):
    groups = {}
    for s in scores: groups.setdefault(str(s["tags"].get(dim)), []).append(s["score"])
    mu0 = sum(s["score"] for s in scores) / len(scores)
    var = max(1e-4, sum((s["score"] - mu0) ** 2 for s in scores) / max(1, len(scores) - 1))
    res = {}
    for k, xs in groups.items():  # Normal-Normal posterior, prior = channel mean worth MIN_N videos
        n = len(xs); m = (mu0 * MIN_N + sum(xs)) / (MIN_N + n); sd = math.sqrt(var / (MIN_N + n))
        res[k] = {"n": n, "mean": round(sum(xs) / n, 3), "posterior": round(m, 3), "ci90": [round(m - 1.645 * sd, 3), round(m + 1.645 * sd, 3)], "sd": sd, "trusted": n >= MIN_N}
    return res


def report():
    sc = video_scores()
    if not sc: print("No audience data yet. Nothing to learn from; no numbers are shown until real analytics exist."); return
    print(f"Measured: {len(sc)} videos, sources {sorted({s['source'] for s in sc})}, periods {sorted({s['period'] for s in sc})}")
    for d in DIMS:
        print(f"\n{d}"); a = arms(sc, d)
        for k, v in sorted(a.items(), key=lambda x: -x[1]["posterior"]):
            print(f"  {k:<20} n={v['n']:<3} mean={v['mean']:.3f} posterior={v['posterior']:.3f} 90%={v['ci90']} {'' if v['trusted'] else '(too few videos)'}")


def plan(n=10, seed=None):
    sc = video_scores(); rnd = random.Random(seed)
    if len(sc) < 2 * MIN_N:
        print(f"Only {len(sc)} videos with data (need {2 * MIN_N}). Plan = even rotation across genres, no learning claims.")
        for i in range(n): print(f"  {i + 1}. genre={GENRES[i % len(GENRES)]}")
        return
    A = {d: arms(sc, d) for d in DIMS}
    # exploration: 30% of slots go to the least-tested genres, so Lotus stays multi-genre and new genres get data
    seen = {g: A["genre"].get(g, {"n": 0})["n"] for g in GENRES}
    k = max(1, round(EXPLORE * n))
    picks = [{"genre": g, "why": "explore"} for g in sorted(GENRES, key=lambda g: seen[g])[:k]]
    while len(picks) < n:
        picks.append({"why": "exploit"})
    G = {g: json.loads((Path(__file__).parent / f"genres/{g}.json").read_text()) for g in GENRES}
    allowed = lambda g, d: {"structure": G[g]["structures"], "hook_type": G[g]["hooks"], "ending_type": G[g]["endings"]}.get(d)
    ts = lambda arms_d, opts: max(opts, key=lambda a_: rnd.gauss(arms_d[a_]["posterior"], arms_d[a_]["sd"]) if a_ in arms_d else rnd.random())
    for p in picks:
        if "genre" not in p: p["genre"] = ts(A["genre"], GENRES)  # Thompson sampling
        g = p["genre"]
        for d in ("structure", "hook_type", "ending_type"):
            p[d] = ts(A[d], allowed(g, d))  # only choices the genre module allows
        p["format"] = "series" if g == "series" else "short"
    for i, p in enumerate(picks): print(f"  {i + 1}. " + ", ".join(f"{k}={v}" for k, v in p.items()))


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a: print(__doc__); sys.exit()
    cmd = a[0]
    if cmd == "link":
        tags = json.loads(Path(a[2]).read_text()); c = db()
        c.execute("insert or replace into videos values(?,?,?,?)", (a[1], tags["story_id"], json.dumps(tags), datetime.datetime.utcnow().isoformat(timespec="seconds"))); c.commit(); print("linked", a[1], tags["story_id"])
    elif cmd == "ingest-csv": ingest_csv(a[1])
    elif cmd == "ingest-api": ingest_api(*a[1:])
    elif cmd == "auth":
        from yt_auth import login; login(a[1], open_browser="--no-browser" not in a)
    elif cmd == "sync":
        from yt_auth import access_token
        if not access_token(): print("Analytics not connected yet (T-046): nothing to sync, nothing claimed."); sys.exit()
        ids = [r[0] for r in db().execute("select video_id from videos")]
        if not ids: print("No published videos are linked yet."); sys.exit()
        for v in ids:
            try: ingest_api(v)
            except Exception as e: print("failed", v, e)
        report()
    elif cmd == "ingest-retention":
        c = db()
        for r in csv.reader(open(a[2])):
            if r and num(r[0]) is not None: c.execute("insert or replace into retention values(?,?,?)", (a[1], num(r[0]), num(r[1])))
        c.commit(); print("ok")
    elif cmd == "report": report()
    elif cmd == "plan": plan(int(a[1]) if len(a) > 1 else 10)
