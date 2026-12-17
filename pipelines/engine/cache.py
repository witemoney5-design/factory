"""Content-addressed cache in HOME/cache.

Task-level key = sha256(kind, handler version, canonical params, outputs of every dependency (including the
content hashes of files they reference) and content hashes of the handler's declared input files). So a changed
input file or a changed upstream result gives a new key: the old entry is simply never looked up again.
A cached result is only reused while every file it references still has the recorded content.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path

from pipelines import common
from pipelines.engine import db


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


def params_hash(params: dict) -> str:
    return hashlib.sha256(canonical(params).encode()).hexdigest()


def _sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def file_hash(path, con=None) -> str | None:
    """sha256 of a file's content, memoised by (size, mtime_ns) in eng_filehash. Directories hash their sorted
    tree (relative names + file hashes). Missing paths return None."""
    p = Path(path)
    if p.is_dir():
        h = hashlib.sha256()
        for sub in sorted(x for x in p.rglob("*") if x.is_file()):
            h.update(str(sub.relative_to(p)).encode() + b"\0" + (file_hash(sub, con) or "").encode() + b"\n")
        return "dir:" + h.hexdigest()
    try:
        st = p.stat()
    except OSError:
        return None
    own = con is None
    con = con or db.connect()
    try:
        row = con.execute("SELECT size, mtime_ns, sha256 FROM eng_filehash WHERE path=?", (str(p),)).fetchone()
        if row and row["size"] == st.st_size and row["mtime_ns"] == st.st_mtime_ns:
            return row["sha256"]
        digest = _sha256_file(p)
        con.execute("INSERT OR REPLACE INTO eng_filehash(path,size,mtime_ns,sha256) VALUES(?,?,?,?)",
                    (str(p), st.st_size, st.st_mtime_ns, digest))
        return digest
    finally:
        if own:
            con.close()


def referenced_files(obj) -> list[str]:
    """Absolute paths of existing files mentioned anywhere in a JSON value."""
    out = []
    if isinstance(obj, dict):
        for v in obj.values():
            out += referenced_files(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            out += referenced_files(v)
    elif isinstance(obj, str) and obj.startswith("/") and len(obj) < 4096:
        try:
            if os.path.isfile(obj):
                out.append(obj)
        except OSError:
            pass
    return sorted(set(out))


def task_key(kind: str, version: str, params: dict, dep_outputs: dict, input_files: list, con=None) -> str:
    deps = {name: {"outputs": outs, "files": {f: file_hash(f, con) for f in referenced_files(outs)}}
            for name, outs in sorted(dep_outputs.items())}
    files = {str(f): file_hash(f, con) for f in sorted(set(map(str, input_files or [])))}
    blob = canonical({"kind": kind, "version": version, "params": params, "deps": deps, "inputs": files})
    return hashlib.sha256(blob.encode()).hexdigest()


class Cache:
    """ctx.cache: content-addressed get/put. Values are JSON-serialisable; files go through put_file/get_file."""

    def __init__(self, kind: str = "ctx", root: Path | None = None):
        self.kind = kind
        self.root = Path(root) if root else common.HOME / "cache"

    # keys -----------------------------------------------------------------
    @staticmethod
    def key(*parts, files=()) -> str:
        h = hashlib.sha256(canonical(list(parts)).encode())
        for f in sorted(map(str, files)):
            h.update(f.encode() + b"\0" + (file_hash(f) or "missing").encode())
        return h.hexdigest()

    def _entry(self, key: str) -> Path:
        return self.root / key[:2] / f"{key}.json"

    def _stat(self, field: str) -> None:
        con = db.connect()
        try:
            db.bump_cache_stat(con, self.kind, field)
        finally:
            con.close()

    # JSON values ------------------------------------------------------------
    def get(self, key: str, default=None, *, record: bool = True):
        p = self._entry(key)
        try:
            entry = json.loads(p.read_text())
        except (OSError, json.JSONDecodeError):
            if record:
                self._stat("misses")
            return default
        for f, digest in entry.get("files", {}).items():
            if file_hash(f) != digest:  # a referenced file changed or vanished: the entry is stale
                if record:
                    self._stat("misses")
                return default
        if record:
            self._stat("hits")
        return entry["value"]

    def put(self, key: str, value, *, record: bool = True) -> None:
        p = self._entry(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        files = {f: file_hash(f) for f in referenced_files(value)}
        tmp = p.with_suffix(f".tmp{os.getpid()}")
        tmp.write_text(canonical({"value": value, "files": files, "kind": self.kind, "ts": common.now()}))
        tmp.replace(p)
        if record:
            self._stat("puts")

    def has(self, key: str) -> bool:
        return self.get(key, None, record=False) is not None

    # files ------------------------------------------------------------------
    def put_file(self, key: str, src) -> Path:
        dst = self.root / "blobs" / key[:2] / key
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_suffix(f".tmp{os.getpid()}")
        shutil.copyfile(src, tmp)
        tmp.replace(dst)
        self._stat("puts")
        return dst

    def get_file(self, key: str) -> Path | None:
        dst = self.root / "blobs" / key[:2] / key
        self._stat("hits" if dst.exists() else "misses")
        return dst if dst.exists() else None
