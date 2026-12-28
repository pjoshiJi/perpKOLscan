#!/usr/bin/env bash
# perpKOLscan Daily Auto-Update Pipeline
# 1. Day-0 live WebSocket capture + KOL wallet graph connections (sub-accounts & internal sends)
# 2. 16-builder SocialFi & KOL roster sync + name enrichment + auto-profiling
# 3. Live Hyperliquid perp position rescan (divergence, entry check, liq clusters, flips)
# 4. Refreshes public/data/*.json and README.md live scan stats
# 5. Commits ONLY data/, public/data/, and README.md and pushes to GitHub (triggers GitHub Pages deploy)
set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
LOCK_FILE="/tmp/perpkolscan-daily.lock"
if [ -n "${PYTHON_BIN:-}" ]; then PY="${PYTHON_BIN}"; elif [ -x "/workspace/kol-traders/.venv/bin/python" ]; then PY="/workspace/kol-traders/.venv/bin/python"; else PY="python3"; fi
SSH_KEY="${PJOSHIJI_SSH_KEY:-/root/.ssh/id_ed25519_pjoshiji}"

exec 9>"${LOCK_FILE}"
flock -n 9 || { echo "[perpkolscan] daily run already in progress, skipping"; exit 0; }

echo "=== perpKOLscan daily run start $(date -u +%FT%TZ) ==="
cd "${ROOT_DIR}"

rc=0
"${PY}" pipeline/discover_live_ws.py --duration "${WS_DURATION:-20}" --max-check "${WS_MAX_CHECK:-40}" || true
"${PY}" pipeline/discover_connections.py --batch "${CONN_BATCH:-80}" --workers 5 || true
"${PY}" pipeline/sync_socialfi_roster.py --profile-batch "${PROFILE_BATCH:-150}" --profile-workers "${PROFILE_WORKERS:-6}" || { echo "[perpkolscan] roster sync failed"; rc=1; }
if [ "$rc" -eq 0 ]; then
  "${PY}" pipeline/rescan_kols.py --limit "${SCAN_LIMIT:-2500}" --workers "${SCAN_WORKERS:-10}" || { echo "[perpkolscan] position rescan failed"; rc=1; }
fi
if [ "$rc" -eq 0 ]; then
  mkdir -p public/data
  cp data/*.json public/data/
  "${PY}" pipeline/update_readme_stats.py || { echo "[perpkolscan] readme update failed"; rc=1; }
fi

if [ "$rc" -eq 0 ] && [ -d "${ROOT_DIR}/.git" ] && [ -f "${SSH_KEY}" ] && [ "${SKIP_GIT_PUSH:-0}" != "1" ]; then
  git add data/ public/data/ README.md
  if ! git diff --cached --quiet; then
    DAY_STAMP="$(date -u +%Y-%m-%d)"
    git -c user.name="Prafull Joshi" -c user.email="joshijiprafull@gmail.com" commit -m "Daily data & README scan update (${DAY_STAMP})"
    GIT_SSH_COMMAND="ssh -i ${SSH_KEY} -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new" git push origin main || { echo "[perpkolscan] git push failed"; rc=1; }
  else
    echo "[perpkolscan] no data/README diff to push"
  fi
fi

echo "=== perpKOLscan daily run end $(date -u +%FT%TZ) rc=$rc ==="
exit "$rc"