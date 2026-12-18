"""rsc_ tables (true-story research, T-067). Exactly as SCHEMA.md; `notes` (referenced there) and the additive
rsc_features table (enrichment inputs such as media-hit counts) are the only extras."""
from __future__ import annotations

import json
import sqlite3

from pipelines import common

SCHEMA = """
CREATE TABLE IF NOT EXISTS rsc_candidates(
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  category TEXT NOT NULL,
  year INTEGER,
  place TEXT,
  summary TEXT,
  discovered_via TEXT,
  wikidata_qid TEXT,
  sitelinks INTEGER,
  status TEXT NOT NULL DEFAULT 'lead' CHECK(status IN ('lead','researching','verified','disputed_core','rejected','produced')),
  score REAL,
  score_detail TEXT,
  dedupe_key TEXT,
  notes TEXT,
  created TEXT NOT NULL,
  updated TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS rsc_cand_qid ON rsc_candidates(wikidata_qid);
CREATE INDEX IF NOT EXISTS rsc_cand_key ON rsc_candidates(dedupe_key);
CREATE INDEX IF NOT EXISTS rsc_cand_cat ON rsc_candidates(category, status);
CREATE TABLE IF NOT EXISTS rsc_sources(
  id INTEGER PRIMARY KEY,
  candidate_id TEXT NOT NULL REFERENCES rsc_candidates(id) ON DELETE CASCADE,
  url TEXT NOT NULL,
  title TEXT,
  publisher TEXT,
  published TEXT,
  accessed TEXT,
  kind TEXT NOT NULL CHECK(kind IN ('primary','secondary','tertiary')),
  independence_group TEXT,
  credibility TEXT CHECK(credibility IN ('high','medium','low')),
  licence TEXT,
  notes TEXT
);
CREATE INDEX IF NOT EXISTS rsc_src_cand ON rsc_sources(candidate_id);
CREATE TABLE IF NOT EXISTS rsc_claims(
  id INTEGER PRIMARY KEY,
  candidate_id TEXT NOT NULL REFERENCES rsc_candidates(id) ON DELETE CASCADE,
  text TEXT NOT NULL,
  claim_type TEXT NOT NULL CHECK(claim_type IN ('fact','allegation','eyewitness','theory','folklore','unresolved')),
  status TEXT NOT NULL DEFAULT 'unverified' CHECK(status IN ('verified','single_source','disputed','unverified','false')),
  source_ids TEXT NOT NULL DEFAULT '[]',
  note TEXT,
  checked TEXT
);
CREATE INDEX IF NOT EXISTS rsc_claim_cand ON rsc_claims(candidate_id);
CREATE TABLE IF NOT EXISTS rsc_scripts(
  candidate_id TEXT NOT NULL REFERENCES rsc_candidates(id) ON DELETE CASCADE,
  version INTEGER NOT NULL,
  beats TEXT NOT NULL,
  words INTEGER,
  est_seconds REAL,
  created TEXT NOT NULL,
  PRIMARY KEY(candidate_id, version)
);
-- additive: enrichment inputs for scoring (media-hit counts etc.), one JSON value per key
CREATE TABLE IF NOT EXISTS rsc_features(
  candidate_id TEXT NOT NULL REFERENCES rsc_candidates(id) ON DELETE CASCADE,
  key TEXT NOT NULL,
  value TEXT NOT NULL,
  ts TEXT NOT NULL,
  PRIMARY KEY(candidate_id, key)
);
"""


def connect() -> sqlite3.Connection:
    con = common.db()
    con.executescript(SCHEMA)
    return con


init_db = connect


def jload(v, default=None):
    if v is None:
        return default
    try:
        return json.loads(v)
    except (TypeError, ValueError):
        return default


def set_feature(con, cid: str, key: str, value) -> None:
    con.execute("INSERT INTO rsc_features(candidate_id,key,value,ts) VALUES(?,?,?,?) "
                "ON CONFLICT(candidate_id,key) DO UPDATE SET value=excluded.value, ts=excluded.ts",
                (cid, key, json.dumps(value), common.now()))


def features(con, cid: str) -> dict:
    return {r["key"]: jload(r["value"]) for r in con.execute("SELECT key,value FROM rsc_features WHERE candidate_id=?", (cid,))}
