#!/usr/bin/env bash
# FACTORY installer for an Oracle Cloud Always Free Arm VM (Ubuntu 24.04, aarch64). PREPARED, NOT RUN BY FACTORY.
#
#   bash install.sh --check                      # dry run: checks only, changes nothing (no root needed)
#   sudo bash install.sh --apply                 # install packages, Node 22, user, venv, Remotion deps, systemd units
#   sudo bash install.sh --apply --tailscale     # ... and join the owner's tailnet (asks for the auth key, hidden input)
#   sudo bash install.sh --apply --with-studio   # ... and the CPU image-model venv (large download: torch)
#
# Secrets: the Tailscale auth key is read from the terminal (or TS_AUTHKEY in the environment) at run time,
# written only to a mode-600 file in /run (tmpfs) for `tailscale up`, and deleted right after. It is never
# written to the repository, cloud-init user data, logs or shell history.
# Network: nothing listens on a public interface. The dashboard binds 127.0.0.1; `tailscale serve` publishes it
# inside the tailnet only (HTTPS on <machine>.<tailnet>.ts.net). No Oracle security-list change is needed.
set -euo pipefail

MODE="" ; WITH_TS=0 ; WITH_STUDIO=0
for a in "$@"; do
  case "$a" in
    --check) MODE=check ;;
    --apply) MODE=apply ;;
    --tailscale) WITH_TS=1 ;;
    --with-studio) WITH_STUDIO=1 ;;
    -h|--help) sed -n '2,15p' "$0"; exit 0 ;;
    *) echo "unknown option $a" >&2; exit 2 ;;
  esac
done
[ -n "$MODE" ] || { sed -n '2,15p' "$0"; exit 2; }

SRC_REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
FUSER=factory
FHOME_DIR=/home/$FUSER
REPO=$FHOME_DIR/factory
FACTORY_HOME=$FHOME_DIR/.factory
VENV=$FHOME_DIR/venv
NODE_DIR=/opt/node22
NODE_MAJOR=22
# Chromium (Remotion headless shell) runtime libraries, Remotion's Linux dependency list for Ubuntu
# (libasound2 is libasound2t64 on 24.04).
APT_PKGS=(python3 python3-venv python3-pip git ffmpeg sqlite3 curl ca-certificates xz-utils unzip fonts-dejavu-core
          libnss3 libdbus-1-3 libatk1.0-0t64 libgbm1 libasound2t64 libxrandr2 libxkbcommon0 libxfixes3 libxcomposite1
          libxdamage1 libatk-bridge2.0-0t64 libpango-1.0-0 libcairo2 libcups2t64)

FAIL=0 ; WARN=0
ok()   { printf '  [ok]   %s\n' "$*"; }
warn() { printf '  [warn] %s\n' "$*"; WARN=$((WARN+1)); }
bad()  { printf '  [FAIL] %s\n' "$*"; FAIL=$((FAIL+1)); }
step() { printf '\n== %s\n' "$*"; }

checks() {
  step "Checks"
  . /etc/os-release 2>/dev/null || true
  if [ "${ID:-}" = ubuntu ] && [ "${VERSION_ID:-}" = "24.04" ]; then ok "Ubuntu 24.04"; else bad "needs Ubuntu 24.04 (found ${PRETTY_NAME:-unknown})"; fi
  arch=$(uname -m)
  if [ "$arch" = aarch64 ]; then ok "arch aarch64 (Ampere A1)"; else warn "arch $arch: the Oracle Always Free target is aarch64; continuing is fine for a test machine"; fi
  glibc=$(getconf GNU_LIBC_VERSION 2>/dev/null | awk '{print $2}'); glibc=${glibc:-0}
  if awk "BEGIN{exit !($glibc >= 2.35)}"; then ok "glibc $glibc (Remotion needs 2.35+)"; else bad "glibc $glibc < 2.35"; fi
  mem_gb=$(awk '/MemTotal/{printf "%.1f", $2/1048576}' /proc/meminfo)
  if awk "BEGIN{exit !($mem_gb >= 7.5)}"; then ok "RAM ${mem_gb} GB"; else warn "RAM ${mem_gb} GB: renders need about 3 GB each; Always Free gives 12 GB"; fi
  free_gb=$(df -Pk / | awk 'NR==2{printf "%.0f", $4/1048576}')
  if [ "$free_gb" -ge 20 ]; then ok "disk free ${free_gb} GB on /"; else bad "disk free ${free_gb} GB on / (need 20+)"; fi
  if command -v systemctl >/dev/null && [ -d /run/systemd/system ]; then ok "systemd is PID 1"; else warn "systemd is not running here (containers): units cannot be enabled on this machine"; fi
  if command -v python3 >/dev/null && python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then ok "python3 $(python3 -V | cut -d' ' -f2)"; else bad "python3 3.11+ missing (apt installs it)"; fi
  if [ -f "$SRC_REPO/pipelines/common.py" ] && [ -f "$SRC_REPO/infrastructure/schedule.json" ]; then ok "repository at $SRC_REPO"; else bad "run this from inside a FACTORY checkout"; fi
  python3 -c "import json,sys; json.load(open('$SRC_REPO/infrastructure/schedule.json'))" 2>/dev/null && ok "schedule.json parses" || bad "schedule.json invalid"
  for u in "$SRC_REPO"/infrastructure/systemd/*.service "$SRC_REPO"/infrastructure/systemd/*.timer; do
    [ -f "$u" ] || bad "missing unit files"
  done
  ok "$(ls "$SRC_REPO"/infrastructure/systemd/*.{service,timer} | wc -l) systemd unit files present"
  if command -v systemd-analyze >/dev/null; then
    if systemd-analyze verify --man=no "$SRC_REPO"/infrastructure/systemd/*.{service,timer} >/dev/null 2>&1; then ok "systemd-analyze verify passes"; else warn "systemd-analyze verify reported problems (the factory user may not exist yet)"; fi
  fi
  if command -v tailscale >/dev/null; then ok "tailscale installed ($(tailscale version | head -1))"; else ok "tailscale not installed yet (installed with --tailscale)"; fi
  pub=$(ss -Htln 2>/dev/null | awk '{print $4}' | grep -vE '^(127\.|\[::1\]|::1|100\.)' | grep -vE ':22$' || true)
  if [ -z "$pub" ]; then ok "no public listeners except SSH"; else warn "listening on public interfaces: $(echo $pub | tr '\n' ' ')"; fi
  if [ "$MODE" = apply ] && [ "$(id -u)" -ne 0 ]; then bad "--apply needs root (sudo)"; fi
  printf '\nChecks: %d failed, %d warnings\n' "$FAIL" "$WARN"
}

install_node() {
  if [ -x "$NODE_DIR/bin/node" ] && "$NODE_DIR/bin/node" -v | grep -q "^v$NODE_MAJOR\."; then ok "Node $("$NODE_DIR/bin/node" -v) present"; return; fi
  local arch; case "$(uname -m)" in aarch64) arch=arm64 ;; x86_64) arch=x64 ;; *) echo "unsupported arch"; exit 1 ;; esac
  local base="https://nodejs.org/dist/latest-v$NODE_MAJOR.x" tmp; tmp=$(mktemp -d)
  curl -fsSL "$base/SHASUMS256.txt" -o "$tmp/SHASUMS256.txt"
  local file; file=$(grep -oE "node-v$NODE_MAJOR\.[0-9]+\.[0-9]+-linux-$arch\.tar\.xz" "$tmp/SHASUMS256.txt" | head -1)
  curl -fsSL "$base/$file" -o "$tmp/$file"
  (cd "$tmp" && grep " $file\$" SHASUMS256.txt | sha256sum -c -)   # checksum from nodejs.org (signature not checked)
  rm -rf "$NODE_DIR" && mkdir -p "$NODE_DIR" && tar -xJf "$tmp/$file" -C "$NODE_DIR" --strip-components=1
  rm -rf "$tmp"; ok "Node $("$NODE_DIR/bin/node" -v) in $NODE_DIR"
}

install_tailscale() {
  step "Tailscale (owner's tailnet; personal plan)"
  if ! command -v tailscale >/dev/null; then
    curl -fsSL https://pkgs.tailscale.com/stable/ubuntu/noble.noarmor.gpg -o /usr/share/keyrings/tailscale-archive-keyring.gpg
    curl -fsSL https://pkgs.tailscale.com/stable/ubuntu/noble.tailscale-keyring.list -o /etc/apt/sources.list.d/tailscale.list
    apt-get update -q && apt-get install -y -q tailscale
  fi
  systemctl enable --now tailscaled
  if tailscale status >/dev/null 2>&1; then ok "already in a tailnet"; else
    local key="${TS_AUTHKEY:-}"
    if [ -z "$key" ]; then read -r -s -p "Tailscale auth key (input hidden): " key; echo; fi
    [ -n "$key" ] || { echo "no auth key given"; exit 1; }
    local kf; kf=$(mktemp -p /run tskey.XXXXXX); chmod 600 "$kf"; printf '%s' "$key" > "$kf"; unset key TS_AUTHKEY
    tailscale up --auth-key="file:$kf" --hostname=factory --ssh=false
    shred -u "$kf" 2>/dev/null || rm -f "$kf"
  fi
  # HTTPS inside the tailnet only (needs "HTTPS certificates" enabled once in the Tailscale admin console)
  tailscale serve --bg --https=443 "http://127.0.0.1:8787" && ok "dashboard at https://$(tailscale status --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))')"
}

apply() {
  step "Packages"
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -q
  apt-get install -y -q "${APT_PKGS[@]}"
  step "Node $NODE_MAJOR"; install_node
  step "User and folders"
  id "$FUSER" >/dev/null 2>&1 || useradd --create-home --shell /bin/bash "$FUSER"
  passwd -l "$FUSER" >/dev/null
  install -d -m 700 -o "$FUSER" -g "$FUSER" "$FACTORY_HOME" "$FACTORY_HOME/secrets"
  if [ ! -d "$REPO/.git" ]; then
    if [ "$SRC_REPO" != "$REPO" ]; then sudo -u "$FUSER" git clone --no-hardlinks "$SRC_REPO" "$REPO"; fi
  fi
  ok "repository at $REPO (update later with: sudo -u $FUSER git -C $REPO pull)"
  step "Python venv for model work"
  [ -d "$VENV" ] || sudo -u "$FUSER" python3 -m venv "$VENV"
  if [ "$WITH_STUDIO" = 1 ] && [ -f "$REPO/prototypes/studio/requirements.txt" ]; then
    sudo -u "$FUSER" "$VENV/bin/pip" install -q --upgrade pip
    sudo -u "$FUSER" "$VENV/bin/pip" install -q -r "$REPO/prototypes/studio/requirements.txt"
  fi
  step "Remotion dependencies"
  if [ -f "$REPO/prototypes/remotion-lab/package-lock.json" ]; then
    sudo -u "$FUSER" env PATH="$NODE_DIR/bin:$PATH" npm --prefix "$REPO/prototypes/remotion-lab" ci --no-audit --no-fund
    sudo -u "$FUSER" env PATH="$NODE_DIR/bin:$PATH" bash -c "cd '$REPO/prototypes/remotion-lab' && npx remotion browser ensure" || warn "remotion browser ensure failed; renders download it on first use"
  fi
  step "systemd units"
  install -d -m 755 /etc/factory
  [ -f /etc/factory/factory.env ] || install -m 644 "$REPO/infrastructure/systemd/factory.env" /etc/factory/factory.env
  install -m 644 "$REPO"/infrastructure/systemd/*.service "$REPO"/infrastructure/systemd/*.timer /etc/systemd/system/
  systemctl daemon-reload
  systemctl enable --now factory-dashboard.service factory-scheduler.timer factory-watchdog.timer factory-backup.timer
  systemctl enable factory-engine.service   # started by the owner once the first productions are ready: systemctl start factory-engine
  (cd "$REPO" && sudo -u "$FUSER" env FACTORY_HOME="$FACTORY_HOME" python3 -c "from pipelines.ops import dashboard; dashboard.ensure_token()")
  sudo -u "$FUSER" bash -c "cd '$REPO' && FACTORY_HOME='$FACTORY_HOME' python3 -m pipelines.ops.memory ingest >/dev/null"
  ok "dashboard token in $FACTORY_HOME/secrets/dashboard_token (show it: sudo -u $FUSER cat $FACTORY_HOME/secrets/dashboard_token)"
  [ "$WITH_TS" = 1 ] && install_tailscale
  step "Done"
  systemctl --no-pager list-timers 'factory-*' || true
}

checks
if [ "$MODE" = check ]; then
  printf '\nDry run only: nothing was changed. Steps --apply would run: apt packages (%d), Node %s from nodejs.org with SHA-256 check,\n' "${#APT_PKGS[@]}" "$NODE_MAJOR"
  printf 'user %s, %s (700), venv %s, npm ci in prototypes/remotion-lab, systemd units to /etc/systemd/system, dashboard token%s.\n' \
    "$FUSER" "$FACTORY_HOME" "$VENV" "$([ "$WITH_TS" = 1 ] && echo ', Tailscale join and tailscale serve' || true)"
  [ "$FAIL" -eq 0 ] || exit 1
  exit 0
fi
[ "$FAIL" -eq 0 ] || { echo "fix the failed checks first"; exit 1; }
apply
