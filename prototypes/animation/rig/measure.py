"""Run a command, then print wall time and peak RSS of the largest child process (Measured).
Usage: python3 measure.py <label> <cmd...>   (appends one JSON line to $MEASURE_LOG if set)"""
import json, os, resource, subprocess, sys, time
label, cmd = sys.argv[1], sys.argv[2:]
t = time.time()
rc = subprocess.call(cmd)
rec = {"step": label, "rc": rc, "wall_s": round(time.time() - t, 1),
       "peak_rss_gb": round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024 / 1024, 2), "end": time.strftime("%H:%M:%S")}
print("MEASURE " + json.dumps(rec), flush=True)
if os.environ.get("MEASURE_LOG"):
    with open(os.environ["MEASURE_LOG"], "a") as f: f.write(json.dumps(rec) + "\n")
sys.exit(rc)
