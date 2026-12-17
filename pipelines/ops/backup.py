"""Backups of FACTORY runtime state (never secrets).

  python3 -m pipelines.ops.backup run [--min-age-hours H]   # make one, rotate, record in ops_backups
  python3 -m pipelines.ops.backup verify [--latest | PATH]   # restore into a temp dir and check it
  python3 -m pipelines.ops.backup list
  python3 -m pipelines.ops.backup restore PATH --to DIR      # restore into DIR (never over a live HOME)

Archive HOME/backups/factory-<UTC stamp>.tar.gz holds:
  db/factory.db     consistent copy through SQLite's online backup API (safe while services write)
  control/**        owner settings and the STOP flag
  state/**          other state files (not the live database, its WAL, locks or caches)
  logs/**           structured logs
  MANIFEST.json     sha256 and size of every member, row count of every table
Excluded: secrets/, backups/, cache/, tmp/, and any file whose name looks like a credential.
Rotation keeps the 7 newest, the newest of each of the last 4 ISO weeks and of the last 6 months.
Copies stay on the same disk: an off-machine copy (for example Oracle Object Storage, 20 GB Always Free)
needs the owner's credentials and is documented in infrastructure/README.md, not done here.
"""
from __future__ import annotations

import argparse, datetime as dt, hashlib, io, json, os, re, shutil, sqlite3, sys, tarfile, tempfile, time
from pathlib import Path

from pipelines import common
from pipelines.ops.db import init_db, beat

EXCLUDE_DIRS = {"secrets", "backups", "cache", "tmp"}
SECRET_NAME = re.compile(r"(token|secret|password|passwd|credential|\.key$|\.pem$|^\.env|id_rsa|id_ed25519)", re.I)
SKIP_STATE = re.compile(r"(^factory\.db(-wal|-shm|-journal)?$|\.lock$|\.tmp$)")
KEEP_NEWEST, KEEP_WEEKS, KEEP_MONTHS = 7, 4, 6


def backup_dir() -> Path:
    d = common.HOME / "backups"
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    return d


def _sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _db_snapshot(dest: Path) -> dict:
    src = common.db()
    out = sqlite3.connect(dest)
    try:
        src.backup(out, pages=256, sleep=0.01)  # online backup API, small steps: light on CPU and locks
    finally:
        src.close()
    counts = {r[0]: out.execute(f'SELECT COUNT(*) FROM "{r[0]}"').fetchone()[0]
              for r in out.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
    out.close()
    return counts


def _members(home: Path):
    """(arcname, path) for control/, state/ and logs/, skipping excluded dirs and credential-like names."""
    for top in ("control", "state", "logs"):
        base = home / top
        if not base.is_dir():
            continue
        for root, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS and not SECRET_NAME.search(d)]
            for fn in sorted(files):
                p = Path(root) / fn
                rel = p.relative_to(home)
                if SECRET_NAME.search(fn) or p.is_symlink():
                    continue
                if top == "state" and SKIP_STATE.search(fn):
                    continue
                yield str(rel), p


def run(min_age_hours: float = 0.0) -> dict:
    con = init_db()
    beat("backup")
    if min_age_hours:
        last = con.execute("SELECT ts, path FROM ops_backups ORDER BY ts DESC LIMIT 1").fetchone()
        if last and Path(last["path"]).exists():
            age_h = (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(last["ts"])).total_seconds() / 3600
            if age_h < min_age_hours:
                con.close()
                return {"skipped": f"latest backup is {age_h:.1f} h old (< {min_age_hours} h)", "path": last["path"]}
    t0 = time.monotonic()
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest = backup_dir() / f"factory-{stamp}.tar.gz"
    manifest = {"created": common.now(), "home": str(common.HOME), "format": 1, "files": {}, "tables": {}}
    with tempfile.TemporaryDirectory(dir=backup_dir()) as td:
        snap = Path(td) / "factory.db"
        manifest["tables"] = _db_snapshot(snap)
        tmp = dest.with_suffix(".partial")
        with tarfile.open(tmp, "w:gz", compresslevel=6) as tar:
            tar.add(snap, arcname="db/factory.db")
            manifest["files"]["db/factory.db"] = {"sha256": _sha256_file(snap), "bytes": snap.stat().st_size}
            for arc, p in _members(common.HOME):
                try:
                    data = p.read_bytes()
                except OSError:
                    continue
                ti = tarfile.TarInfo(arc)
                ti.size, ti.mtime, ti.mode = len(data), int(p.stat().st_mtime), 0o600
                tar.addfile(ti, io.BytesIO(data))
                manifest["files"][arc] = {"sha256": _sha256(data), "bytes": len(data)}
            mb = json.dumps(manifest, indent=1).encode()
            ti = tarfile.TarInfo("MANIFEST.json")
            ti.size, ti.mtime, ti.mode = len(mb), int(time.time()), 0o600
            tar.addfile(ti, io.BytesIO(mb))
        os.chmod(tmp, 0o600)
        tmp.replace(dest)
    digest = _sha256_file(dest)
    con.execute("INSERT INTO ops_backups(ts,path,bytes,sha256,detail) VALUES(?,?,?,?,?)",
                (common.now(), str(dest), dest.stat().st_size, digest,
                 json.dumps({"files": len(manifest["files"]), "tables": len(manifest["tables"]),
                             "seconds": round(time.monotonic() - t0, 2)})))
    con.close()
    removed = rotate()
    common.log("backup", "backup_created", path=str(dest), bytes=dest.stat().st_size, files=len(manifest["files"]),
               removed=len(removed))
    return {"path": str(dest), "bytes": dest.stat().st_size, "sha256": digest, "files": len(manifest["files"]),
            "tables": manifest["tables"], "rotated_out": removed}


def _stamp(p: Path) -> dt.datetime | None:
    m = re.match(r"factory-(\d{8}T\d{6}Z)\.tar\.gz$", p.name)
    return dt.datetime.strptime(m.group(1), "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc) if m else None


def rotate(keep_newest=KEEP_NEWEST, keep_weeks=KEEP_WEEKS, keep_months=KEEP_MONTHS) -> list[str]:
    items = sorted(((s, p) for p in backup_dir().glob("factory-*.tar.gz") if (s := _stamp(p))), reverse=True)
    keep = {p for _, p in items[:keep_newest]}
    weeks, months = {}, {}
    for s, p in items:  # newest first: first seen per bucket is the newest of that bucket
        weeks.setdefault(s.isocalendar()[:2], p)
        months.setdefault((s.year, s.month), p)
    keep |= set(list(weeks.values())[:keep_weeks]) | set(list(months.values())[:keep_months])
    removed = []
    con = init_db()
    for _, p in items:
        if p not in keep:
            p.unlink(missing_ok=True)
            con.execute("UPDATE ops_backups SET detail=COALESCE(detail,'') || ' [rotated out]' WHERE path=?", (str(p),))
            removed.append(p.name)
    con.close()
    return removed


def _safe_extract(tar: tarfile.TarFile, to: Path) -> None:
    to = to.resolve()
    for m in tar.getmembers():
        target = (to / m.name).resolve()
        if not str(target).startswith(str(to) + os.sep) or not (m.isfile() or m.isdir()):
            raise ValueError(f"unsafe member in archive: {m.name}")
    tar.extractall(to, filter="data") if hasattr(tarfile, "data_filter") else tar.extractall(to)


def verify(archive: Path) -> dict:
    """Restore into a temp dir; check every sha256, SQLite integrity and table row counts."""
    archive = Path(archive)
    problems = []
    with tempfile.TemporaryDirectory() as td:
        to = Path(td)
        with tarfile.open(archive, "r:gz") as tar:
            _safe_extract(tar, to)
        man = json.loads((to / "MANIFEST.json").read_text())
        for arc, info in man["files"].items():
            p = to / arc
            if not p.exists():
                problems.append(f"missing {arc}")
            elif _sha256_file(p) != info["sha256"]:
                problems.append(f"checksum mismatch {arc}")
        for arc in man["files"]:
            if SECRET_NAME.search(Path(arc).name) or arc.split("/")[0] in EXCLUDE_DIRS:
                problems.append(f"secret-like file in backup: {arc}")
        dbp = to / "db" / "factory.db"
        c = sqlite3.connect(dbp)
        ic = c.execute("PRAGMA integrity_check").fetchone()[0]
        if ic != "ok":
            problems.append(f"integrity_check: {ic}")
        for t, n in man["tables"].items():
            got = c.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            if got != n:
                problems.append(f"table {t}: {got} rows, manifest says {n}")
        c.close()
    ok = not problems
    con = init_db()
    con.execute("UPDATE ops_backups SET verified=?, verified_ts=? WHERE path=?",
                ("ok" if ok else "failed", common.now(), str(archive)))
    con.close()
    common.log("backup", "backup_verified", level="info" if ok else "error", path=str(archive), problems=problems)
    return {"path": str(archive), "ok": ok, "problems": problems, "files": len(man["files"]), "tables": man["tables"]}


def restore(archive: Path, to: Path, force: bool = False) -> dict:
    """Restore an archive into `to` as a FACTORY_HOME layout (state/factory.db, control/, logs/).
    Refuses the live HOME unless force=True AND emergency STOP is set (services must not be writing)."""
    to = Path(to).resolve()
    if to == common.HOME.resolve():
        if not force or not common.stopped():
            raise PermissionError("restoring over the live HOME needs --force and emergency STOP set")
    v = verify(archive)
    if not v["ok"]:
        raise ValueError(f"archive failed verification: {v['problems']}")
    with tempfile.TemporaryDirectory() as td:
        with tarfile.open(archive, "r:gz") as tar:
            _safe_extract(tar, Path(td))
        src = Path(td)
        (to / "state").mkdir(parents=True, exist_ok=True)
        for sfx in ("-wal", "-shm"):
            (to / "state" / f"factory.db{sfx}").unlink(missing_ok=True)
        shutil.copy2(src / "db" / "factory.db", to / "state" / "factory.db")
        for top in ("control", "state", "logs"):
            if (src / top).is_dir():
                shutil.copytree(src / top, to / top, dirs_exist_ok=True)
    common.log("backup", "backup_restored", archive=str(archive), to=str(to))
    return {"restored_to": str(to), "tables": v["tables"]}


def latest_archive() -> Path | None:
    items = sorted((p for p in backup_dir().glob("factory-*.tar.gz") if _stamp(p)), key=_stamp)
    return items[-1] if items else None


def listing() -> list[dict]:
    con = init_db()
    rows = [dict(r) for r in con.execute("SELECT * FROM ops_backups ORDER BY ts DESC LIMIT 50")]
    con.close()
    for r in rows:
        r["exists"] = Path(r["path"]).exists()
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pipelines.ops.backup")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--min-age-hours", type=float, default=0.0)
    v = sub.add_parser("verify")
    v.add_argument("path", nargs="?")
    v.add_argument("--latest", action="store_true")
    sub.add_parser("list")
    rs = sub.add_parser("restore")
    rs.add_argument("path")
    rs.add_argument("--to", required=True)
    rs.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "run":
        print(json.dumps(run(a.min_age_hours), indent=1))
    elif a.cmd == "verify":
        p = Path(a.path) if a.path else latest_archive()
        if not p:
            print("no backup to verify", file=sys.stderr)
            sys.exit(1)
        res = verify(p)
        print(json.dumps(res, indent=1))
        sys.exit(0 if res["ok"] else 1)
    elif a.cmd == "list":
        for r in listing():
            print(f"{r['ts']}  {r['bytes'] or 0:>10}  verified={r['verified'] or '-':<6} {'' if r['exists'] else '(gone) '}{r['path']}")
    else:
        print(json.dumps(restore(Path(a.path), Path(a.to), a.force), indent=1))


if __name__ == "__main__":
    main()
