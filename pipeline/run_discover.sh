#!/usr/bin/env bash
# perpKOLscan 15-Minute Incremental Discovery & Name Enrichment
# Catches newly created SocialFi/KOL wallets + Hyperliquid leaderboard displayNames quickly without 429 pressure.
set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
LOCK_FILE="/tmp/perpkolscan-discover.lock"
if [ -n "${PYTHON_BIN:-}" ]; then PY="${PYTHON_BIN}"; elif [ -x "/workspace/kol-traders/.venv/bin/python" ]; then PY="/workspace/kol-traders/.venv/bin/python"; else PY="python3"; fi

exec 8>"${LOCK_FILE}"
flock -n 8 || { echo "[perpkolscan] discovery already running, skipping"; exit 0; }

cd "${ROOT_DIR}"
"${PY}" pipeline/sync_socialfi_roster.py --profile-batch "${DISCOVER_PROFILE_BATCH:-40}" --profile-workers 4