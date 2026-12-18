#!/usr/bin/env python3
"""Measure token use from Claude Code transcripts (JSONL). Stdlib only.

usage: token_audit.py FILE_OR_DIR [...] [--top N]
Reports, per transcript: API requests, input/cache-write/cache-read/output tokens
(deduplicated by requestId), and the tool results that put the most text into
context, grouped by tool. Numbers are Measured from the transcript's usage fields;
tool-result size is in characters (about 4 per token, an Assumption).
"""
import json, sys
from collections import Counter, defaultdict
from pathlib import Path

KEYS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")


def files(args):
    for a in args:
        p = Path(a)
        if p.is_dir():
            yield from sorted(x for x in p.rglob("*") if x.suffix in (".jsonl", ".output") and x.is_file())
        elif p.is_file():
            yield p


def audit(path):
    seen, tot = set(), Counter()
    tool_of, res_chars, res_count = {}, Counter(), Counter()
    for line in open(path, errors="replace"):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        m = d.get("message") if isinstance(d, dict) else None
        if not isinstance(m, dict):
            continue
        u, rid = m.get("usage"), d.get("requestId") or m.get("id")
        if u and rid and rid not in seen:
            seen.add(rid)
            for k in KEYS:
                tot[k] += u.get(k) or 0
        for c in m.get("content") if isinstance(m.get("content"), list) else []:
            if not isinstance(c, dict):
                continue
            if c.get("type") == "tool_use":
                tool_of[c.get("id")] = c.get("name", "?")
            elif c.get("type") == "tool_result":
                body = c.get("content")
                n = len(body) if isinstance(body, str) else sum(len(x.get("text", "")) for x in body or [] if isinstance(x, dict))
                name = tool_of.get(c.get("tool_use_id"), "?")
                res_chars[name] += n
                res_count[name] += 1
    return len(seen), tot, res_chars, res_count


def main(argv):
    top = 8
    if "--top" in argv:
        i = argv.index("--top"); top = int(argv[i + 1]); argv = argv[:i] + argv[i + 2:]
    grand, gchars = Counter(), Counter()
    reqs = 0
    for f in files(argv):
        n, tot, rc, cnt = audit(f)
        if not n:
            continue
        reqs += n; grand.update(tot); gchars.update(rc)
        print(f"{f.name[:40]:40} req={n:5} in={tot['input_tokens']:>9,} cw={tot['cache_creation_input_tokens']:>11,} "
              f"cr={tot['cache_read_input_tokens']:>13,} out={tot['output_tokens']:>9,}")
    print(f"TOTAL requests={reqs:,} " + " ".join(f"{l}={grand[k]:,}" for l, k in zip(("input", "cache_write", "cache_read", "output"), KEYS)))
    print("largest tool-result sources (chars into context):")
    for name, ch in gchars.most_common(top):
        print(f"  {name:32} {ch:>12,}")


if __name__ == "__main__":
    main(sys.argv[1:] or ["."])
