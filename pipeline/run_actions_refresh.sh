#!/usr/bin/env bash
# perpKOLscan Autonomous 10-Minute GitHub Actions Refresh Pipeline
# Runs 100% inside GitHub Actions using public Hyperliquid & KOL feeds (zero VPS dependency).
set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
PY="${PYTHON_BIN:-python3}"

export REFRESH_SOURCE="${REFRESH_SOURCE:-github-actions}"
SCAN_LIMIT="${SCAN_LIMIT:-1600}"
SCAN_WORKERS="${SCAN_WORKERS:-16}"
WS_DURATION="${WS_DURATION:-12}"
WS_MAX_CHECK="${WS_MAX_CHECK:-20}"
CONN_BATCH="${CONN_BATCH:-25}"
PROFILE_BATCH="${PROFILE_BATCH:-35}"
PROFILE_WORKERS="${PROFILE_WORKERS:-6}"
BUILDER_DAYS="${BUILDER_DAYS:-4}"

echo "=== perpKOLscan autonomous refresh start $(date -u +%FT%TZ) ==="
cd "${ROOT_DIR}"
mkdir -p pipeline/state data

# Step 1: Day-0 live WebSocket capture (soft-fail)
"${PY}" pipeline/discover_live_ws.py --duration "${WS_DURATION}" --max-check "${WS_MAX_CHECK}" || echo "[actions] day0-ws skipped (non-fatal)"

# Step 2: KOL sub-account & linked-alt graph discovery (soft-fail)
"${PY}" pipeline/discover_connections.py --batch "${CONN_BATCH}" --workers 6 || echo "[actions] connections skipped (non-fatal)"

# Step 3: SocialFi & KOL roster sync + auto-profiling (1 retry)
sync_ok=0
for attempt in 1 2; do
  if "${PY}" pipeline/sync_socialfi_roster.py --profile-batch "${PROFILE_BATCH}" --profile-workers "${PROFILE_WORKERS}" --builder-days "${BUILDER_DAYS}"; then
    sync_ok=1
    break
  fi
  echo "[actions] roster sync attempt ${attempt} failed; retrying in 5s..."
  sleep 5
done

if [ "$sync_ok" -ne 1 ] && [ ! -f pipeline/state/socialfi_roster.json ]; then
  echo "[actions] roster sync failed and no cached roster exists"
  exit 1
fi

# Step 4: Live Hyperliquid perp position rescan (retries built into rescan_kols.py)
# On failure, rescan_kols.py preserves last-good snapshot and writes data/health.json with status=degraded.
if "${PY}" pipeline/rescan_kols.py --limit "${SCAN_LIMIT}" --workers "${SCAN_WORKERS}"; then
  "${PY}" pipeline/update_readme_stats.py || echo "[actions] readme sync skipped (non-fatal)"
  echo "=== perpKOLscan autonomous refresh OK $(date -u +%FT%TZ) ==="
else
  echo "[actions] position rescan degraded; preserved last-good snapshot and updated data/health.json"
  echo "=== perpKOLscan autonomous refresh DEGRADED $(date -u +%FT%TZ) ==="
fi
exit 0
