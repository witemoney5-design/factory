# FACTORY infrastructure (T-055)

Prepared, **not deployed**. Nothing here has created an account, opened a port or spent money.

> **This development container is not a server.** Services started here stop when the container is
> reclaimed (it was reclaimed on 2026-12-17). Running FACTORY around the clock needs the Oracle VM
> (owner task T-011). Until then, start the services by hand for tests (commands at the end).

| Path | What |
| --- | --- |
| `systemd/` | Units: `factory-engine.service`, `factory-dashboard.service`, and timers for scheduler (every 5 min), watchdog (every 5 min) and backup (daily 03:23 UTC). `factory.env` holds non-secret settings |
| `schedule.json` | Recurring jobs run by the scheduler: daily (backup, analytics sync, health check, reserve check, report), weekly (memory refresh, report, restore test, security audit), monthly (report, spend audit, storage audit) |
| `oracle/cloud-init.yaml` | First-boot setup for the VM (packages, `factory` user, 4 GB swap, automatic security updates). No secrets |
| `oracle/install.sh` | `--check` (dry run) and `--apply` (packages, Node 22, venv, Remotion dependencies, units, token; `--tailscale` joins your tailnet) |
| `Dockerfile` | The same stack in a container (alternative; not built here: no Docker daemon in this workspace) |

Hardening in every unit: `NoNewPrivileges`, `ProtectSystem=strict`, `ProtectHome=read-only` with write access
only to `~/.factory` (plus the few repo folders a job writes), `PrivateTmp`, kernel and cgroup protection,
an empty capability set, `MemoryMax` (dashboard 384 MB, engine 10 GB of the 12 GB VM). The dashboard may only
talk to localhost (`IPAddressDeny=any`). Long-running services restart with `Restart=on-failure`; timers rerun
the one-shot jobs, and the scheduler catches up a missed slot once. Validation done here: `bash -n`,
`systemd-analyze verify` (clean) and `systemd-analyze security` (exposure 3.4 to 4.3, "OK"), and
`install.sh --check` (0 failures; warnings: x86_64 instead of aarch64, no systemd in this container).

## Owner steps

Each step says what it costs. **$0** means inside Oracle's Always Free allowance (Verified in
[the research report](../docs/research/2026-12-10-research-report.md#hosting-oracle-cloud-always-free):
2 OCPUs and 12 GB on Ampere A1, 200 GB block storage, 10 TB outbound a month).

1. **Oracle account (T-011)**: sign up and choose the home region; it cannot be changed later and Always Free
   compute lives only there. Cost: $0. ⚠ Oracle asks for a card to verify identity (Assumption in the
   research report). **Do not upgrade to Pay As You Go** unless you decide to: it attaches billing.
2. **Create the VM**: Compute > Instances > Create. Image: Canonical Ubuntu 24.04 (aarch64). Shape:
   VM.Standard.A1.Flex, **2 OCPUs, 12 GB**. Boot volume: keep it **≤ 200 GB in total** across all your volumes
   (100 GB is plenty). Paste `oracle/cloud-init.yaml` as the cloud-init script. Add your SSH public key.
   Cost: $0. ⚠ Billable if you pick another shape, more OCPUs or memory than the free allowance, more than
   200 GB of block storage, more than 5 volume backups, or a paid region feature. "Out of host capacity" is
   a temporary shortage: retry later or try another availability domain (do not upgrade to fix it).
3. **Copy the code**: `ssh ubuntu@<public IP>`, then
   `sudo -iu factory git clone <your FACTORY repository URL> ~/factory` (for a private repository, use a
   read-only deploy key; never paste a token into a command that is saved in history). Cost: $0.
4. **Dry run**: `cd /home/factory/factory && bash infrastructure/oracle/install.sh --check`. Cost: $0.
5. **Tailscale account**: create a free Personal account at tailscale.com (owner action; FACTORY created
   none). In the admin console: create an auth key (one-off, not reusable), and enable **HTTPS
   certificates** (DNS page), which `tailscale serve` needs. Cost: $0 on the Personal plan (Assumption in
   ARCHITECTURE.md; check the plan page). ⚠ HTTPS certificates publish the machine's `*.ts.net` name in
   public Certificate Transparency logs (the name, not the service).
6. **Install**: `sudo bash infrastructure/oracle/install.sh --apply --tailscale` and paste the auth key at the
   hidden prompt. It installs everything, starts the dashboard and timers, and serves the dashboard at
   `https://factory.<your-tailnet>.ts.net` inside your tailnet only. Add `--with-studio` for the CPU image
   models (a large download). Cost: $0 (outbound traffic stays far below the free 10 TB).
7. **iPhone**: install the Tailscale app from the App Store and sign in to the same tailnet; open
   `https://factory.<your-tailnet>.ts.net` in Safari; sign in with the token
   (`sudo -u factory cat /home/factory/.factory/secrets/dashboard_token` on the VM); Share > **Add to
   Home Screen**. The Content Inbox is the first page. Cost: $0.
8. **Start production**: `sudo systemctl start factory-engine` once you want the VM to work. Cost: $0.
9. **Optional notifications** (Controls > "New video ready"): all off by default. ntfy with your own
   server, or ntfy.sh with a random secret topic after you tick the third-party approval (ntfy.sh is a
   free third-party service); or email through SMTP settings you provide (password stored in
   `~/.factory/secrets`). The Inbox badge works without any of them. Cost: $0 for ntfy.sh's free tier and
   most personal SMTP accounts; check your provider.
10. **Optional off-machine backups**: backups rotate in `~/.factory/backups` on the same disk. A copy to
    Oracle Object Storage (20 GB Always Free) needs a bucket and credentials you create; not automated yet.
    ⚠ Billable above 20 GB or 50,000 requests a month.

**Idle reclamation (Verified in the research report):** Oracle may reclaim an Always Free VM whose CPU,
network and memory 95th percentiles all stay under 20% for 7 days. A VM that renders daily stays above
that; an idle one may not. The watchdog's resource samples (`ops_resources`) show the trend.

## Owner-only settings

`budget_usd_monthly` and `public_publishing_approved` change only with `actor="owner"`; software never raises
them and the dashboard does not offer them. Publishing is manual (CONTRACT.md "Manual publishing mode"), so
nothing is uploaded either way. To change the budget by hand on the VM:

```
sudo -u factory bash -c 'cd ~/factory && FACTORY_HOME=~/.factory python3 -c "from pipelines import common; common.update_settings({\"budget_usd_monthly\": 0.0}, actor=\"owner\")"'
```

## Running the services by hand (development, this container)

```
python3 -m pipelines.ops.dashboard --port 8787          # http://127.0.0.1:8787, token: --print-token
python3 -m pipelines.ops.scheduler tick                 # or: list, run <job>
python3 -m pipelines.ops.watchdog tick                  # or: report
python3 -m pipelines.ops.backup run | verify --latest | list | restore <archive> --to <dir>
python3 -m pipelines.ops.memory ingest | query <words> | stats
python3 -m pipelines.ops.audit security | spend | storage
python3 -m pipelines.ops.notify state | test | check
python3 -m pipelines.ops.spend summary
```
