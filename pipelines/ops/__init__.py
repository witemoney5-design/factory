"""FACTORY operations layer (T-055): dashboard, scheduler, watchdog, backups, memory, spend ledger.

Stdlib only. Runtime state lives in common.HOME; see pipelines/CONTRACT.md.
Modules:
  db         ops_ tables (init_db)
  controls   owner controls (settings, STOP)
  approvals  owner decisions (ops_approvals)
  spend      spend ledger (ops_spend), real charges only
  resources  CPU / RAM (cgroup v2 aware) / disk sampler
  subsystems lazy status() of every subsystem
  scheduler  python3 -m pipelines.ops.scheduler tick
  watchdog   python3 -m pipelines.ops.watchdog tick
  backup     python3 -m pipelines.ops.backup run|verify|list|restore
  memory     python3 -m pipelines.ops.memory ingest|query|add|stats|export
  dashboard  python3 -m pipelines.ops.dashboard --port 8787
  status     status() for the dashboard
"""
COMPONENT = "ops"
