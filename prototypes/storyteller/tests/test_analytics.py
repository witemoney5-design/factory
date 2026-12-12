"""Exercises the analytics loop on SYNTHETIC data in a throwaway database. These numbers are test fixtures,
not audience results; nothing here may be quoted as performance."""
import csv, json, os, random, subprocess, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
tmp = Path(tempfile.mkdtemp()); env = {**os.environ, "LOTUS_ANALYTICS_DB": str(tmp / "t.db")}
run = lambda *a: subprocess.run([sys.executable, str(HERE / "analytics.py"), *a], env=env, capture_output=True, text=True).stdout
assert "No audience data yet" in run("report")
rnd = random.Random(1); rows = []
tags = sorted((HERE / "build").glob("*/analytics-tags.json"))
assert tags, "run compile.py --all first"
for i in range(24):
    t = json.loads(tags[i % len(tags)].read_text()); vid = f"SYNTH{i:03d}"
    (tmp / f"{vid}.json").write_text(json.dumps(t)); run("link", vid, str(tmp / f"{vid}.json"))
    pct = 0.45 + (0.2 if t["genre"] == "mystery" else 0) + rnd.uniform(-0.05, 0.05)  # planted effect
    rows.append({"Content": vid, "Views": 1000, "Average view duration": "0:30", "Average percentage viewed (%)": round(pct * 100, 1), "Likes": 30, "Comments added": 5, "Shares": 3, "Subscribers gained": 2})
with open(tmp / "Table data.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(run("ingest-csv", str(tmp / "Table data.csv")).strip())
rep = run("report"); print(rep[:900])
top = [l for l in rep.split("genre\n")[1].splitlines() if l.strip()][0]
assert "mystery" in top, "planted best genre should rank first"
plan = run("plan", "10"); print(plan)
assert plan.count("why=explore") == 3
print("SYNTHETIC TEST PASSED")
