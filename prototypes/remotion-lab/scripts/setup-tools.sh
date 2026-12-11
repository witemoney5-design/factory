#!/usr/bin/env bash
# Fetch the local, free tools the voice pipeline needs (not stored in Git: large binaries).
# Rhubarb Lip Sync 1.14.0 (MIT) for x86-64 Linux, and whisper.cpp 1.5.5 with the base.en model.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ ! -x tools/rhubarb/rhubarb ]; then
  mkdir -p tools && tmp=$(mktemp -d)
  curl -fsSL -o "$tmp/r.zip" https://github.com/DanielSWolf/rhubarb-lip-sync/releases/download/v1.14.0/Rhubarb-Lip-Sync-1.14.0-Linux.zip
  unzip -q "$tmp/r.zip" -d "$tmp" && mv "$tmp/Rhubarb-Lip-Sync-1.14.0-Linux" tools/rhubarb && rm -rf "$tmp"
fi
node -e '
const w = require("@remotion/install-whisper-cpp");
(async () => {
  await w.installWhisperCpp({ to: "whisper.cpp", version: "1.5.5" });
  await w.downloadWhisperModel({ folder: "whisper.cpp", model: "base.en" });
})();'
echo "tools ready"
