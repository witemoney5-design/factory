"""Run a command; append wall time and peak RSS of the largest child (Measured) to $MEASURE_LOG.
Usage: python3 measure.py <label> <cmd...>"""
import json, os, resource, subprocess, sys, time
label, cmd = sys.argv[1], sys.argv[2:]
t = time.time(); start = time.strftime("%H:%M:%S")
rc = subprocess.call(cmd)
rec = {"step": label, "rc": rc, "wall_s": round(time.time() - t, 1), "start": start, "end": time.strftime("%H:%M:%S"),
       "peak_rss_gb": round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024 / 1024, 2)}
print("MEASURE " + json.dumps(rec), flush=True)
with open(os.environ.get("MEASURE_LOG", "/home/user/anim/truth/logs/measure.jsonl"), "a") as f: f.write(json.dumps(rec) + "\n")
sys.exit(rc)
