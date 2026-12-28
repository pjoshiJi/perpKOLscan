#!/usr/bin/env python3
"""
perpKOLscan — Daily SocialFi & KOL Roster Sync
Discovers, merges, deduplicates, and screens public SocialFi & KOL wallets
from local SocialFi collector CSVs and optional public GitHub KOL lists.
Screens out known market makers and high-frequency bots.
"""
import argparse, csv, json, os, re, sys, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SOURCES = ROOT / "pipeline" / "sources.json"
STATE_DIR = ROOT / "pipeline" / "state"
DATA_DIR = ROOT / "data"

EVM_RE = re.compile(r"^0x[a-fA-F0-9]{40}$")
MAX_FILLS_PER_DAY_HUMAN = 1500.0

def clean_handle(val: str) -> str:
    val = (val or "").strip()
    if not val or val.lower() in ("none", "null", "n/a", "-"):
        return ""
    if not val.startswith("@") and " " not in val and len(val) <= 32:
        return "@" + val.lstrip("@")
    return val

def safe_float(val, default=0.0) -> float:
    try: return float(val)
    except (TypeError, ValueError): return default

def safe_int(val, default=0) -> int:
    try: return int(float(val))
    except (TypeError, ValueError): return default

def read_csv_rows(path: Path) -> list:
    if not path.exists(): return []
    with open(path, newline="", encoding="utf-8", errors="replace") as f:
        return list(csv.DictReader(f))

def fetch_public_feed(url: str, timeout: int = 12) -> list:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "perpKOLscan/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = json.loads(resp.read().decode("utf-8", errors="replace"))
        if isinstance(raw, list): return raw
        if isinstance(raw, dict):
            for key in ("kols", "traders", "wallets", "data"):
                if isinstance(raw.get(key), list): return raw[key]
    except Exception as exc:
        print(f"[sync] public feed skipped ({url}): {exc}", file=sys.stderr)
    return []

def atomic_write_json(path: Path, payload: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    os.replace(tmp, path)

def main():
    parser = argparse.ArgumentParser(description="Sync SocialFi & KOL wallet roster")
    parser.add_argument("--sources", default=str(DEFAULT_SOURCES))
    parser.add_argument("--sources-dir", default=None)
    parser.add_argument("--skip-public", action="store_true")
    args = parser.parse_args()

    cfg = json.loads(Path(args.sources).read_text(encoding="utf-8"))
    local_cfg = cfg.get("local_sources", {})
    base_dir = Path(args.sources_dir or os.environ.get("SOCIALFI_SOURCES_DIR") or local_cfg.get("base_dir", "/workspace/kol-traders"))

    bots = set()
    for r in read_csv_rows(base_dir / local_cfg.get("mm_bots_csv", "private-socialfi-meter/mm_bots.csv")):
        addr = (r.get("address") or "").strip().lower()
        if EVM_RE.match(addr): bots.add(addr)

    roster = {}
    platform_counts = {}
    cohort_counts = {"sharp": 0, "fade": 0, "unclassified": 0, "screened_bots": len(bots)}

    def upsert(addr: str, cohort: str, row: dict, source_tag: str):
        addr = (addr or "").strip().lower()
        if not EVM_RE.match(addr) or addr in bots: return
        fpd = safe_float(row.get("fills_per_active_day"))
        if fpd > MAX_FILLS_PER_DAY_HUMAN:
            bots.add(addr)
            return
        name = (row.get("name") or "").strip()
        x_handle = clean_handle(row.get("x_handle") or row.get("twitter") or "")
        platform = (row.get("socialfi_platform") or row.get("source") or source_tag or "SocialFi").strip()
        closed_pnl = safe_float(row.get("closed_pnl"))
        fills = safe_int(row.get("fills"))
        active_days = safe_int(row.get("active_days"))
        existing = roster.get(addr)
        if not existing:
            roster[addr] = {
                "address": addr,
                "name": name if name and not name.lower().startswith("0x") else "",
                "x_handle": x_handle,
                "platform": platform,
                "cohort": cohort,
                "closed_pnl": round(closed_pnl, 2),
                "fills": fills,
                "active_days": active_days,
                "fills_per_day": round(fpd, 1),
                "sources": [source_tag],
            }
        else:
            if not existing["name"] and name and not name.lower().startswith("0x"):
                existing["name"] = name
            if not existing["x_handle"] and x_handle:
                existing["x_handle"] = x_handle
            if existing["cohort"] == "unclassified" and cohort in ("sharp", "fade"):
                existing["cohort"] = cohort
            if fills > existing["fills"]:
                existing["closed_pnl"] = round(closed_pnl, 2)
                existing["fills"] = fills
                existing["active_days"] = active_days
                existing["fills_per_day"] = round(fpd, 1)
            if source_tag not in existing["sources"]:
                existing["sources"].append(source_tag)

    for r in read_csv_rows(base_dir / local_cfg.get("money_making_csv", "private-socialfi-meter/money_making.csv")):
        upsert(r.get("address", ""), "sharp", r, "socialfi_profitable")
    for r in read_csv_rows(base_dir / local_cfg.get("loss_making_csv", "private-socialfi-meter/loss_making.csv")):
        upsert(r.get("address", ""), "fade", r, "socialfi_losing")
    for r in read_csv_rows(base_dir / local_cfg.get("unclassified_csv", "private-socialfi-meter/unclassified.csv")):
        upsert(r.get("address", ""), "unclassified", r, "socialfi_unclassified")
    for r in read_csv_rows(base_dir / local_cfg.get("linked_evm_csv", "parts/pump-kolscan/linked_evm_deduplicated.csv")):
        upsert(r.get("address", ""), "unclassified", r, "kolscan_linked_evm")
    for r in read_csv_rows(base_dir / local_cfg.get("active_csv", "socialfi_traders.csv")):
        upsert(r.get("address", ""), "unclassified", r, "socialfi_active")

    if not args.skip_public:
        for feed in cfg.get("public_feeds", []):
            if not feed.get("enabled"): continue
            for item in fetch_public_feed(feed["url"]):
                if isinstance(item, dict):
                    addr = item.get("address") or item.get("wallet") or item.get("evm") or ""
                    upsert(addr, "unclassified", item, feed.get("name", "public_feed"))

    named_count = 0
    with_x_count = 0
    for entry in roster.values():
        c = entry["cohort"]
        cohort_counts[c] = cohort_counts.get(c, 0) + 1
        p = entry["platform"] or "SocialFi"
        platform_counts[p] = platform_counts.get(p, 0) + 1
        if entry["name"]: named_count += 1
        if entry["x_handle"]: with_x_count += 1

    cohort_counts["screened_bots"] = len(bots)
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    if len(roster) < 100:
        print(f"[sync] ERROR: roster too small ({len(roster)}), refusing to overwrite.", file=sys.stderr)
        sys.exit(1)

    stats = {
        "updated_at": now_iso,
        "total_wallets": len(roster),
        "sharp_wallets": cohort_counts["sharp"],
        "fade_wallets": cohort_counts["fade"],
        "unclassified_wallets": cohort_counts["unclassified"],
        "screened_bots": cohort_counts["screened_bots"],
        "named_kols": named_count,
        "verified_x_handles": with_x_count,
        "top_platforms": sorted(platform_counts.items(), key=lambda x: -x[1])[:8],
    }

    atomic_write_json(STATE_DIR / "socialfi_roster.json", {"updated_at": now_iso, "stats": stats, "wallets": list(roster.values())})
    atomic_write_json(DATA_DIR / "roster_stats.json", stats)
    print(f"[sync] OK: {len(roster)} wallets synced ({cohort_counts['sharp']} sharp, {cohort_counts['fade']} fade, {named_count} named, {with_x_count} X handles, {len(bots)} bots screened)")

if __name__ == "__main__":
    main()