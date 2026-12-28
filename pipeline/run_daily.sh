#!/usr/bin/env bash
# perpKOLscan Daily Auto-Update Pipeline
# 1. Syncs & deduplicates all SocialFi & KOL trader wallets (screens out MM/bots)
# 2. Rescans live Hyperliquid perp positions, entry prices, liquidation clusters & bias flips
set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
LOCK_FILE="/tmp/perpkolscan-daily.lock"
PY="${PYTHON_BIN:-python3}"
exec 9>"${LOCK_FILE}"
flock -n 9 || { echo "[perpkolscan] already running, skipping"; exit 0; }
echo "=== perpKOLscan daily run start $(date -u +%FT%TZ) ==="
cd "${ROOT_DIR}"
rc=0
"${PY}" pipeline/sync_socialfi_roster.py || { echo "[perpkolscan] roster sync failed"; rc=1; }
if [ "$rc" -eq 0 ]; then
  "${PY}" pipeline/rescan_kols.py --limit "${SCAN_LIMIT:-2500}" --workers "${SCAN_WORKERS:-10}" || { echo "[perpkolscan] position rescan failed"; rc=1; }
fi
echo "=== perpKOLscan daily run end $(date -u +%FT%TZ) rc=$rc ==="
exit "$rc"