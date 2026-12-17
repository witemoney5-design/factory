"""Tiny JSON Schema validator (standard library only) for the Lotus universe.

Supports the subset used in universe/schema.json: type (string or list), required, properties,
additionalProperties (bool), enum, pattern, items, minItems, maxItems, minimum, maximum, anyOf, $ref (#/$defs/x).
validate(value, name) -> list of "path: problem" strings (empty when valid).
"""
import json, re
from pathlib import Path

SCHEMA = json.loads((Path(__file__).parent / "schema.json").read_text())
_TYPES = {"string": str, "object": dict, "array": list, "boolean": bool, "null": type(None)}


def _is(v, t):
    if t == "integer": return isinstance(v, int) and not isinstance(v, bool)
    if t == "number": return isinstance(v, (int, float)) and not isinstance(v, bool)
    return isinstance(v, _TYPES[t])


def _check(v, s, path, out):
    if "$ref" in s:
        s = {**SCHEMA["$defs"][s["$ref"].split("/")[-1]], **{k: x for k, x in s.items() if k != "$ref"}}
    if "anyOf" in s:
        if not any(not _check(v, sub, path, []) for sub in s["anyOf"]):
            out.append(f"{path}: matches none of the allowed forms")
        return out
    t = s.get("type")
    if t is not None:
        ts = t if isinstance(t, list) else [t]
        if not any(_is(v, x) for x in ts):
            out.append(f"{path}: expected {'/'.join(ts)}, got {type(v).__name__}"); return out
    if "enum" in s and v not in s["enum"]:
        out.append(f"{path}: {v!r} not one of {s['enum']}")
    if isinstance(v, str) and "pattern" in s and not re.search(s["pattern"], v):
        out.append(f"{path}: {v!r} does not match {s['pattern']}")
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        if "minimum" in s and v < s["minimum"]: out.append(f"{path}: {v} < {s['minimum']}")
        if "maximum" in s and v > s["maximum"]: out.append(f"{path}: {v} > {s['maximum']}")
    if isinstance(v, dict):
        for k in s.get("required", []):
            if k not in v: out.append(f"{path}: missing '{k}'")
        props = s.get("properties", {})
        for k, x in v.items():
            if k in props: _check(x, props[k], f"{path}.{k}", out)
            elif s.get("additionalProperties") is False: out.append(f"{path}: unexpected key '{k}'")
    if isinstance(v, list):
        if "minItems" in s and len(v) < s["minItems"]: out.append(f"{path}: fewer than {s['minItems']} items")
        if "maxItems" in s and len(v) > s["maxItems"]: out.append(f"{path}: more than {s['maxItems']} items")
        if "items" in s:
            for i, x in enumerate(v): _check(x, s["items"], f"{path}[{i}]", out)
    return out


def validate(value, name, path=None):
    """Validate value against $defs[name]. Returns a list of problems."""
    return _check(value, {"$ref": f"#/$defs/{name}"}, path or name, [])
