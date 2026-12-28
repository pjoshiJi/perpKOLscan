#!/usr/bin/env python3
"""
perpKOLscan — Active SocialFi & KOL Discovery + Automatic Profile Classifier
Discovers newly created SocialFi & KOL wallets from:
  1. Hyperliquid public daily builder-fill archives (FOMO perps, Pumpfun perps)
  2. Hyperliquid public Mainnet leaderboard (with live displayName + PnL profiling)
  3. Public GitHub KOL / KOLScan JSON feeds
  4. Local SocialFi collector CSVs (kol_traders.csv, socialfi_traders.csv, classified cohorts, KOLScan linked EVM)
Tracks permanent first_seen timestamps, enriches perps names/X handles, and
auto-classifies wallets into Platform Profile + Trader Cohort (sharp, fade, fresh, mm_bot).
"""
import argparse, concurrent.futures, csv, json, os, re, sys, time, urllib.error, urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SOURCES = ROOT / "pipeline" / "sources.json"
STATE_DIR = ROOT / "pipeline" / "state"
DATA_DIR = ROOT / "data"
HL_INFO_URL = "https://api.hyperliquid.xyz/info"
EVM_RE = re.compile(r"^0x[a-fA-F0-9]{40}$")
LZ4_MAGIC = b"\x04\x22\x4d\x18"
MAX_FILLS_PER_DAY_HUMAN = 1500.0
MIN_FILLS_TO_CLASSIFY = 5

def clean_handle(val: str) -> str:
    val = (val or "").strip()
    if not val or val.lower() in ("none", "null", "n/a", "-"):
        return ""
    if not val.startswith("@") and " " not in val and len(val) <= 32:
        return "@" + val.lstrip("@")
    return val

def clean_name(val: str) -> str:
    val = (val or "").strip()
    if not val or val.lower() in ("none", "null", "n/a", "-") or val.lower().startswith("0x"):
        return ""
    return val[:48]

def normalize_platform(raw: str) -> str:
    s = (raw or "").lower()
    if "fomo" in s: return "FOMO perps"
    if "pump" in s: return "Pumpfun perps"
    if "gmgn" in s or "hypememe" in s: return "GMGN perps"
    if "kolscan" in s or "insider-live" in s or "kol-quest" in s: return "KOLScan"
    if "hyperliquid" in s or "leaderboard" in s or "hyperdash" in s: return "Hyperliquid Leaderboard"
    return "Other SocialFi"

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

def atomic_write_json(path: Path, payload: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    os.replace(tmp, path)

def fetch_json(url: str, timeout: int = 20):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "perpKOLscan/1.1"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception as exc:
        print(f"[sync] fetch skipped ({url}): {exc}", file=sys.stderr)
        return None

def fetch_builder_day(builder: str, day: str) -> set:
    """Download a single Hyperliquid daily builder-fill .csv.lz4 archive if published."""
    try:
        import lz4.frame
    except ImportError:
        return set()
    url = f"https://stats-data.hyperliquid.xyz/Mainnet/builder_fills/{builder}/{day}.csv.lz4"
    req = urllib.request.Request(url, headers={"User-Agent": "perpKOLscan/1.1"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read()
        if len(data) < 200 or data[:4] != LZ4_MAGIC:
            return set()
        text = lz4.frame.decompress(data).decode("utf-8", errors="replace")
        users = set()
        for i, line in enumerate(text.splitlines()):
            if i == 0: continue
            parts = line.split(",")
            if len(parts) >= 2:
                u = parts[1].strip().lower()
                if EVM_RE.match(u): users.add(u)
        return users
    except urllib.error.HTTPError as e:
        # S3 returns 403 for days not yet published by Hyperliquid
        if e.code != 403:
            print(f"[sync] builder {builder[:8]} {day} HTTP {e.code}", file=sys.stderr)
        return set()
    except Exception:
        return set()

def hl_post(payload: dict, timeout: int = 10, retries: int = 2):
    body = json.dumps(payload).encode("utf-8")
    for attempt in range(retries + 1):
        req = urllib.request.Request(HL_INFO_URL, data=body, headers={"Content-Type": "application/json", "User-Agent": "perpKOLscan/1.1"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < retries:
                time.sleep(0.9 * (attempt + 1))
                continue
            return None
        except Exception:
            if attempt < retries:
                time.sleep(0.4 * (attempt + 1))
                continue
            return None
    return None

def auto_profile_wallet(addr: str) -> dict | None:
    """Query Hyperliquid userFills to classify a new/fresh wallet into sharp, fade, mm_bot, or fresh."""
    fills = hl_post({"type": "userFills", "user": addr})
    if not isinstance(fills, list):
        return None
    if len(fills) == 0:
        return {"cohort": "fresh", "closed_pnl": 0.0, "fills": 0, "active_days": 0, "fills_per_day": 0.0}
    days = set()
    closed_pnl = 0.0
    closed_count = 0
    for f in fills:
        ts = safe_int(f.get("time"))
        if ts > 0: days.add(ts // 86400000)
        cpnl = safe_float(f.get("closedPnl"))
        if abs(cpnl) > 0:
            closed_pnl += cpnl
            closed_count += 1
    active_days = max(1, len(days))
    fpd = round(len(fills) / active_days, 1)
    if fpd > MAX_FILLS_PER_DAY_HUMAN:
        cohort = "mm_bot"
    elif closed_count >= MIN_FILLS_TO_CLASSIFY or len(fills) >= 15:
        cohort = "sharp" if closed_pnl > 0 else "fade"
    else:
        cohort = "fresh"
    return {"cohort": cohort, "closed_pnl": round(closed_pnl, 2), "fills": len(fills), "active_days": active_days, "fills_per_day": fpd}

def main():
    parser = argparse.ArgumentParser(description="Active SocialFi & KOL wallet discovery + auto-profiler")
    parser.add_argument("--sources", default=str(DEFAULT_SOURCES))
    parser.add_argument("--sources-dir", default=None)
    parser.add_argument("--skip-public", action="store_true")
    parser.add_argument("--profile-batch", type=int, default=120, help="Max fresh/unclassified wallets to live-profile via HL userFills per run")
    parser.add_argument("--profile-workers", type=int, default=6)
    args = parser.parse_args()

    cfg = json.loads(Path(args.sources).read_text(encoding="utf-8"))
    local_cfg = cfg.get("local_sources", {})
    base_dir = Path(args.sources_dir or os.environ.get("SOCIALFI_SOURCES_DIR") or local_cfg.get("base_dir", "/workspace/kol-traders"))

    now_dt = datetime.now(timezone.utc)
    now_iso = now_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    cutoff_24h = now_dt - timedelta(hours=24)

    # Load persistent first_seen registry + previously auto-profiled cache
    first_seen_path = STATE_DIR / "first_seen.json"
    profile_cache_path = STATE_DIR / "profile_cache.json"
    first_seen_map = json.loads(first_seen_path.read_text(encoding="utf-8")) if first_seen_path.exists() else {}
    is_bootstrap = len(first_seen_map) == 0
    profile_cache = json.loads(profile_cache_path.read_text(encoding="utf-8")) if profile_cache_path.exists() else {}

    bots = set()
    for r in read_csv_rows(base_dir / local_cfg.get("mm_bots_csv", "private-socialfi-meter/mm_bots.csv")):
        addr = (r.get("address") or "").strip().lower()
        if EVM_RE.match(addr): bots.add(addr)

    roster = {}
    new_this_run = 0

    def upsert(addr: str, cohort: str, name: str, x_handle: str, platform_raw: str, closed_pnl: float, fills: int, active_days: int, fpd: float, source_tag: str):
        nonlocal new_this_run
        addr = (addr or "").strip().lower()
        if not EVM_RE.match(addr) or addr in bots: return
        if fpd > MAX_FILLS_PER_DAY_HUMAN:
            bots.add(addr)
            roster.pop(addr, None)
            return
        nm = clean_name(name)
        xh = clean_handle(x_handle)
        plat = normalize_platform(platform_raw)
        if addr not in first_seen_map:
            # On initial bootstrap, mark existing historical wallets older than 24h so new_wallets_24h only counts genuinely new discoveries
            first_seen_map[addr] = (now_dt - timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ") if is_bootstrap else now_iso
            if not is_bootstrap: new_this_run += 1
        existing = roster.get(addr)
        if not existing:
            roster[addr] = {
                "address": addr, "name": nm, "x_handle": xh, "platform": plat,
                "cohort": cohort, "closed_pnl": round(closed_pnl, 2), "fills": fills,
                "active_days": active_days, "fills_per_day": round(fpd, 1),
                "first_seen": first_seen_map[addr], "sources": [source_tag],
            }
        else:
            if not existing["name"] and nm: existing["name"] = nm
            if not existing["x_handle"] and xh: existing["x_handle"] = xh
            if existing["platform"] == "Other SocialFi" and plat != "Other SocialFi": existing["platform"] = plat
            if existing["cohort"] in ("fresh", "unclassified") and cohort in ("sharp", "fade"):
                existing["cohort"] = cohort
            if fills > existing["fills"] or (existing["closed_pnl"] == 0 and closed_pnl != 0):
                existing["closed_pnl"] = round(closed_pnl, 2)
                existing["fills"] = max(existing["fills"], fills)
                existing["active_days"] = max(existing["active_days"], active_days)
                existing["fills_per_day"] = round(max(existing["fills_per_day"], fpd), 1)
            if source_tag not in existing["sources"]:
                existing["sources"].append(source_tag)

    # 1. Local classified cohorts (authoritative historical fills/PnL)
    for r in read_csv_rows(base_dir / local_cfg.get("money_making_csv", "private-socialfi-meter/money_making.csv")):
        upsert(r.get("address", ""), "sharp", r.get("name", ""), r.get("x_handle", ""), r.get("socialfi_platform", ""), safe_float(r.get("closed_pnl")), safe_int(r.get("fills")), safe_int(r.get("active_days")), safe_float(r.get("fills_per_active_day")), "socialfi_profitable")
    for r in read_csv_rows(base_dir / local_cfg.get("loss_making_csv", "private-socialfi-meter/loss_making.csv")):
        upsert(r.get("address", ""), "fade", r.get("name", ""), r.get("x_handle", ""), r.get("socialfi_platform", ""), safe_float(r.get("closed_pnl")), safe_int(r.get("fills")), safe_int(r.get("active_days")), safe_float(r.get("fills_per_active_day")), "socialfi_losing")
    for r in read_csv_rows(base_dir / local_cfg.get("unclassified_csv", "private-socialfi-meter/unclassified.csv")):
        upsert(r.get("address", ""), "fresh", r.get("name", ""), r.get("x_handle", ""), r.get("socialfi_platform", ""), safe_float(r.get("closed_pnl")), safe_int(r.get("fills")), safe_int(r.get("active_days")), safe_float(r.get("fills_per_active_day")), "socialfi_fresh")

    # 2. Local KOLScan linked EVM + full active/combined/inactive SocialFi rosters (catches all 130K+ EVM addresses + reactivations)
    for r in read_csv_rows(base_dir / local_cfg.get("linked_evm_csv", "parts/pump-kolscan/linked_evm_deduplicated.csv")):
        upsert(r.get("address", ""), "fresh", r.get("name", ""), r.get("x_handle", ""), "KOLScan", 0.0, 0, 0, 0.0, "kolscan_linked_evm")
    for key_name, tag in (("active_csv", "socialfi_active"), ("combined_csv", "kol_traders_combined"), ("inactive_csv", "socialfi_inactive")):
        p = base_dir / local_cfg.get(key_name, "")
        for r in read_csv_rows(p):
            upsert(r.get("address", ""), "fresh", r.get("name", ""), r.get("x_handle", ""), r.get("socialfi_platform") or r.get("app") or "", 0.0, 0, 0, 0.0, tag)

    # 3. Live Hyperliquid Public Mainnet Leaderboard (48K+ wallets with displayName + allTime PnL!)
    hl_lb_added = 0
    if not args.skip_public:
        lb_url = cfg.get("hyperliquid_leaderboard_url")
        lb_data = fetch_json(lb_url, timeout=25) if lb_url else None
        if isinstance(lb_data, dict):
            for row in lb_data.get("leaderboardRows") or []:
                addr = (row.get("ethAddress") or "").strip().lower()
                if not EVM_RE.match(addr): continue
                dname = clean_name(row.get("displayName") or "")
                # Extract allTime PnL and volume for instant zero-rate-limit profiling
                all_pnl, all_vlm = 0.0, 0.0
                for win in row.get("windowPerformances") or []:
                    if isinstance(win, list) and len(win) == 2 and win[0] == "allTime" and isinstance(win[1], dict):
                        all_pnl = safe_float(win[1].get("pnl"))
                        all_vlm = safe_float(win[1].get("vlm"))
                        break
                # Always ingest named leaderboard traders or those with meaningful volume (> $50K) or already in roster
                if dname or all_vlm >= 50000 or addr in roster:
                    cohort = "sharp" if (all_vlm >= 25000 and all_pnl > 0) else ("fade" if (all_vlm >= 25000 and all_pnl < 0) else "fresh")
                    was_new = addr not in roster
                    upsert(addr, cohort, dname, "", "Hyperliquid Leaderboard", all_pnl, 10 if all_vlm >= 25000 else 0, 5 if all_vlm >= 25000 else 0, 0.0, "hl_leaderboard")
                    if was_new: hl_lb_added += 1

        # 4. Live Hyperliquid Builder-Fill Daily Archives (FOMO perps + Pumpfun perps, last 4 days)
        builder_found = 0
        for b_addr, b_plat in (cfg.get("hyperliquid_builders") or {}).items():
            for delta_d in range(1, 5):
                day_str = (now_dt - timedelta(days=delta_d)).strftime("%Y%m%d")
                users = fetch_builder_day(b_addr, day_str)
                if users:
                    for u in users:
                        if u not in roster: builder_found += 1
                        upsert(u, "fresh", "", "", b_plat, 0.0, 0, 0, 0.0, f"hl_builder_{day_str}")

        # 5. Public GitHub KOL / KOLScan JSON feeds
        for feed in cfg.get("public_feeds", []):
            if not feed.get("enabled"): continue
            raw = fetch_json(feed["url"], timeout=15)
            items = raw if isinstance(raw, list) else (raw.get("kols") or raw.get("traders") or raw.get("wallets") or raw.get("data") or []) if isinstance(raw, dict) else []
            for item in items:
                if not isinstance(item, dict): continue
                addr = item.get("address") or item.get("wallet") or item.get("evm") or ""
                upsert(addr, "fresh", item.get("name") or item.get("username") or "", item.get("x_handle") or item.get("twitter") or "", feed.get("platform", "KOLScan"), 0.0, 0, 0, 0.0, feed.get("name", "public_feed"))

    # Apply previously cached auto-profile results first
    for addr, prof in profile_cache.items():
        if addr in roster and roster[addr]["cohort"] == "fresh":
            if prof.get("cohort") == "mm_bot":
                bots.add(addr)
                roster.pop(addr, None)
            elif prof.get("cohort") in ("sharp", "fade"):
                roster[addr]["cohort"] = prof["cohort"]
                roster[addr]["closed_pnl"] = prof.get("closed_pnl", 0.0)
                roster[addr]["fills"] = prof.get("fills", 0)
                roster[addr]["active_days"] = prof.get("active_days", 0)
                roster[addr]["fills_per_day"] = prof.get("fills_per_day", 0.0)

    # 6. Live rate-limit-safe auto-profiling batch for remaining fresh/new wallets (prioritize named & newest)
    fresh_candidates = [w for w in roster.values() if w["cohort"] == "fresh"]
    fresh_candidates.sort(key=lambda w: (1 if (w["x_handle"] or w["name"]) else 0, w["first_seen"]), reverse=True)
    to_profile = fresh_candidates[: max(0, args.profile_batch)]
    profiled_now = 0
    graduated_now = 0
    if to_profile and not args.skip_public:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.profile_workers) as ex:
            for w, res in zip(to_profile, ex.map(lambda x: auto_profile_wallet(x["address"]), to_profile)):
                if not res: continue
                profiled_now += 1
                res["profiled_at"] = now_iso
                profile_cache[w["address"]] = res
                if res["cohort"] == "mm_bot":
                    bots.add(w["address"])
                    roster.pop(w["address"], None)
                    graduated_now += 1
                elif res["cohort"] in ("sharp", "fade"):
                    w["cohort"] = res["cohort"]
                    w["closed_pnl"] = res["closed_pnl"]
                    w["fills"] = res["fills"]
                    w["active_days"] = res["active_days"]
                    w["fills_per_day"] = res["fills_per_day"]
                    graduated_now += 1

    # Compute profile breakdowns & new_wallets_24h
    cohort_counts = Counter()
    platform_counts = Counter()
    new_24h_by_platform = Counter()
    named_count, with_x_count, new_24h_total = 0, 0, 0
    for entry in roster.values():
        cohort_counts[entry["cohort"]] += 1
        platform_counts[entry["platform"]] += 1
        if entry["name"]: named_count += 1
        if entry["x_handle"]: with_x_count += 1
        try:
            fs_dt = datetime.strptime(entry["first_seen"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            if fs_dt >= cutoff_24h:
                new_24h_total += 1
                new_24h_by_platform[entry["platform"]] += 1
        except Exception:
            pass

    if len(roster) < 100:
        print(f"[sync] ERROR: roster too small ({len(roster)}), refusing to overwrite.", file=sys.stderr)
        sys.exit(1)

    stats = {
        "updated_at": now_iso,
        "total_wallets": len(roster),
        "new_wallets_24h": new_24h_total,
        "new_wallets_24h_by_platform": dict(new_24h_by_platform.most_common()),
        "sharp_wallets": cohort_counts["sharp"],
        "fade_wallets": cohort_counts["fade"],
        "fresh_wallets": cohort_counts["fresh"],
        "screened_bots": len(bots),
        "named_kols": named_count,
        "verified_x_handles": with_x_count,
        "auto_profiled_this_run": profiled_now,
        "graduated_this_run": graduated_now,
        "platform_breakdown": dict(platform_counts.most_common()),
        "top_platforms": platform_counts.most_common(8),
    }

    atomic_write_json(first_seen_path, first_seen_map)
    atomic_write_json(profile_cache_path, profile_cache)
    atomic_write_json(STATE_DIR / "socialfi_roster.json", {"updated_at": now_iso, "stats": stats, "wallets": list(roster.values())})
    atomic_write_json(DATA_DIR / "roster_stats.json", stats)
    print(f"[sync] OK: {len(roster)} wallets ({cohort_counts['sharp']} sharp, {cohort_counts['fade']} fade, {cohort_counts['fresh']} fresh, {len(bots)} bots) | new_24h={new_24h_total} | named={named_count} | x={with_x_count} | profiled={profiled_now} (grad={graduated_now})")

if __name__ == "__main__":
    main()