#!/usr/bin/env python3
"""
perpKOLscan — Active SocialFi & KOL Discovery, Auto-Profiler & Daily Self-Pruning Roster (v3)
1. Adds all new SocialFi & KOL wallets automatically (16 verified HL builders, Day-0 WS,
   KOL sub-accounts & internal-send alts, HL leaderboard, public feeds, local collectors).
2. Tracks permanent first_seen and rolling last_active timestamps per wallet.
3. Automatically removes non-qualifying wallets from the active roster (preserving them in
   pipeline/state/archived_wallets.json — never deleting raw history):
   - MM/HFT bots (fills_per_active_day > 1500 or MM blocklist)
   - Inactive > 20 days with no live open positions or recent fills
4. Automatically re-activates archived wallets the moment they trade again.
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
INACTIVE_PRUNE_DAYS = 20

def clean_handle(val: str) -> str:
    val = (val or "").strip()
    if not val or val.lower() in ("none", "null", "n/a", "-"): return ""
    if not val.startswith("@") and " " not in val and len(val) <= 32: return "@" + val.lstrip("@")
    return val

def clean_name(val: str) -> str:
    val = (val or "").strip()
    if not val or val.lower() in ("none", "null", "n/a", "-") or val.lower().startswith("0x"): return ""
    return val[:48]

def normalize_platform(raw: str) -> str:
    sl = (raw or "").strip().lower()
    if "phantom" in sl: return "Phantom Perps"
    if "fomo" in sl: return "FOMO perps"
    if "pump" in sl: return "Pumpfun perps"
    if "invo" in sl: return "Invo"
    if "trust" in sl: return "Trust Wallet"
    if "metamask" in sl: return "MetaMask Perps"
    if "liquid perps" in sl: return "Liquid Perps"
    if "rabby" in sl: return "Rabby Perps"
    if "legend" in sl: return "Legend Trade"
    if "axiom" in sl: return "Axiom Perps"
    if "bitget" in sl: return "Bitget Wallet"
    if "hyperdash" in sl: return "Hyperdash"
    if "insilico" in sl: return "Insilico Terminal"
    if "based" in sl: return "BasedApp"
    if "dreamcash" in sl: return "Dreamcash"
    if "rainbow" in sl: return "Rainbow"
    if "gmgn" in sl or "hypememe" in sl: return "GMGN perps"
    if "kolscan" in sl or "insider-live" in sl or "kol-quest" in sl: return "KOLScan"
    if "hyperliquid" in sl or "leaderboard" in sl: return "Hyperliquid Leaderboard"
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

def parse_iso(ts: str):
    try: return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except Exception: return None

def fetch_json(url: str, timeout: int = 20):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "perpKOLscan/1.3"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception as exc:
        print(f"[sync] fetch skipped ({url}): {exc}", file=sys.stderr)
        return None

def fetch_builder_day(builder: str, day: str) -> set | None:
    try: import lz4.frame
    except ImportError: return None
    url = f"https://stats-data.hyperliquid.xyz/Mainnet/builder_fills/{builder}/{day}.csv.lz4"
    req = urllib.request.Request(url, headers={"User-Agent": "perpKOLscan/1.3"})
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = resp.read()
        if len(data) < 200 or data[:4] != LZ4_MAGIC: return None
        text = lz4.frame.decompress(data).decode("utf-8", errors="replace")
        users = set()
        for i, line in enumerate(text.splitlines()):
            if i == 0: continue
            parts = line.split(",")
            if len(parts) >= 2:
                u = parts[1].strip().lower()
                if EVM_RE.match(u): users.add(u)
        return users
    except Exception:
        return None

def hl_post(payload: dict, timeout: int = 10, retries: int = 2):
    body = json.dumps(payload).encode("utf-8")
    for attempt in range(retries + 1):
        req = urllib.request.Request(HL_INFO_URL, data=body, headers={"Content-Type": "application/json", "User-Agent": "perpKOLscan/1.3"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < retries:
                time.sleep(0.9 * (attempt + 1)); continue
            return None
        except Exception:
            if attempt < retries:
                time.sleep(0.4 * (attempt + 1)); continue
            return None
    return None

def auto_profile_wallet(addr: str) -> dict | None:
    fills = hl_post({"type": "userFills", "user": addr})
    if not isinstance(fills, list): return None
    if len(fills) == 0:
        return {"cohort": "fresh", "closed_pnl": 0.0, "fills": 0, "active_days": 0, "fills_per_day": 0.0, "latest_fill_iso": ""}
    days, closed_pnl, closed_count, max_ts = set(), 0.0, 0, 0
    for f in fills:
        ts = safe_int(f.get("time"))
        if ts > 0:
            days.add(ts // 86400000)
            if ts > max_ts: max_ts = ts
        cpnl = safe_float(f.get("closedPnl"))
        if abs(cpnl) > 0: closed_pnl += cpnl; closed_count += 1
    active_days = max(1, len(days))
    fpd = round(len(fills) / active_days, 1)
    latest_iso = datetime.fromtimestamp(max_ts / 1000.0, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if max_ts > 0 else ""
    if fpd > MAX_FILLS_PER_DAY_HUMAN: cohort = "mm_bot"
    elif closed_count >= MIN_FILLS_TO_CLASSIFY or len(fills) >= 15: cohort = "sharp" if closed_pnl > 0 else "fade"
    else: cohort = "fresh"
    return {"cohort": cohort, "closed_pnl": round(closed_pnl, 2), "fills": len(fills), "active_days": active_days, "fills_per_day": fpd, "latest_fill_iso": latest_iso}

def main():
    parser = argparse.ArgumentParser(description="Active SocialFi & KOL discovery, auto-profiling & daily pruning")
    parser.add_argument("--sources", default=str(DEFAULT_SOURCES))
    parser.add_argument("--sources-dir", default=None)
    parser.add_argument("--skip-public", action="store_true")
    parser.add_argument("--profile-batch", type=int, default=120)
    parser.add_argument("--profile-workers", type=int, default=6)
    parser.add_argument("--builder-days", type=int, default=4)
    args = parser.parse_args()

    cfg = json.loads(Path(args.sources).read_text(encoding="utf-8"))
    local_cfg = cfg.get("local_sources", {})
    base_dir = Path(args.sources_dir or os.environ.get("SOCIALFI_SOURCES_DIR") or local_cfg.get("base_dir", "/workspace/kol-traders"))

    now_dt = datetime.now(timezone.utc)
    now_iso = now_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    cutoff_24h = now_dt - timedelta(hours=24)
    cutoff_20d = now_dt - timedelta(days=INACTIVE_PRUNE_DAYS)

    first_seen_path = STATE_DIR / "first_seen.json"
    last_active_path = STATE_DIR / "last_active.json"
    archived_path = STATE_DIR / "archived_wallets.json"
    profile_cache_path = STATE_DIR / "profile_cache.json"
    builder_cache_path = STATE_DIR / "builder_wallets_cache.json"

    first_seen_map = json.loads(first_seen_path.read_text(encoding="utf-8")) if first_seen_path.exists() else {}
    is_bootstrap = len(first_seen_map) == 0
    last_active_map = json.loads(last_active_path.read_text(encoding="utf-8")) if last_active_path.exists() else {}
    prev_archived = json.loads(archived_path.read_text(encoding="utf-8")).get("wallets", {}) if archived_path.exists() else {}
    profile_cache = json.loads(profile_cache_path.read_text(encoding="utf-8")) if profile_cache_path.exists() else {}
    builder_cache = json.loads(builder_cache_path.read_text(encoding="utf-8")) if builder_cache_path.exists() else {"days_done": [], "wallets": {}}

    # Load live open-position addresses from existing kol_snapshot.json so open traders are NEVER pruned
    open_pos_addrs = set()
    snap_path = DATA_DIR / "kol_snapshot.json"
    if snap_path.exists():
        try:
            sdoc = json.loads(snap_path.read_text(encoding="utf-8"))
            for k in ("sharp_kols", "fade_kols"):
                for t in sdoc.get(k) or []:
                    a = (t.get("address") or "").lower()
                    if EVM_RE.match(a): open_pos_addrs.add(a)
        except Exception: pass

    bots = set()
    for r in read_csv_rows(base_dir / local_cfg.get("mm_bots_csv", "private-socialfi-meter/mm_bots.csv")):
        addr = (r.get("address") or "").strip().lower()
        if EVM_RE.match(addr): bots.add(addr)

    # Track explicitly inactive wallets from local collector so we archive them unless they show fresh activity
    explicit_inactive = set()
    for r in read_csv_rows(base_dir / local_cfg.get("inactive_csv", "socialfi_traders_inactive.csv")):
        addr = (r.get("address") or "").strip().lower()
        if EVM_RE.match(addr): explicit_inactive.add(addr)

    roster = {}
    archived = dict(prev_archived)

    def mark_active(addr: str, active_iso: str):
        if not active_iso: return
        prev = last_active_map.get(addr, "")
        if not prev or active_iso > prev:
            last_active_map[addr] = active_iso

    def upsert(addr: str, cohort: str, name: str, x_handle: str, platform_raw: str, closed_pnl: float, fills: int, active_days: int, fpd: float, source_tag: str, active_iso: str = "", linked_parent: str = "", connection_type: str = ""):
        addr = (addr or "").strip().lower()
        if not EVM_RE.match(addr): return
        if addr in bots or fpd > MAX_FILLS_PER_DAY_HUMAN:
            bots.add(addr)
            roster.pop(addr, None)
            archived[addr] = {"address": addr, "reason": "mm_bot_screened", "platform": normalize_platform(platform_raw), "archived_at": now_iso, "last_active": last_active_map.get(addr, "")}
            return
        nm = clean_name(name)
        xh = clean_handle(x_handle)
        plat = normalize_platform(platform_raw)
        if addr not in first_seen_map:
            first_seen_map[addr] = (now_dt - timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ") if is_bootstrap else now_iso
        if active_iso: mark_active(addr, active_iso)
        existing = roster.get(addr)
        if not existing:
            roster[addr] = {
                "address": addr, "name": nm, "x_handle": xh, "platform": plat,
                "cohort": cohort, "closed_pnl": round(closed_pnl, 2), "fills": fills,
                "active_days": active_days, "fills_per_day": round(fpd, 1),
                "first_seen": first_seen_map[addr], "last_active": last_active_map.get(addr, ""),
                "sources": [source_tag], "linked_parent": linked_parent, "connection_type": connection_type,
            }
        else:
            if not existing["name"] and nm: existing["name"] = nm
            if not existing["x_handle"] and xh: existing["x_handle"] = xh
            if existing["platform"] == "Other SocialFi" and plat != "Other SocialFi": existing["platform"] = plat
            if not existing.get("linked_parent") and linked_parent:
                existing["linked_parent"] = linked_parent; existing["connection_type"] = connection_type
            if existing["cohort"] in ("fresh", "unclassified") and cohort in ("sharp", "fade"):
                existing["cohort"] = cohort
            if fills > existing["fills"] or (existing["closed_pnl"] == 0 and closed_pnl != 0):
                existing["closed_pnl"] = round(closed_pnl, 2)
                existing["fills"] = max(existing["fills"], fills)
                existing["active_days"] = max(existing["active_days"], active_days)
                existing["fills_per_day"] = round(max(existing["fills_per_day"], fpd), 1)
            if last_active_map.get(addr, "") > existing.get("last_active", ""):
                existing["last_active"] = last_active_map[addr]
            if source_tag not in existing["sources"]: existing["sources"].append(source_tag)

    # 0. Preserve existing cached roster & live snapshot KOLs so pure-Actions runs never lose wallets
    prev_roster_path = STATE_DIR / "socialfi_roster.json"
    if prev_roster_path.exists():
        try:
            for w in (json.loads(prev_roster_path.read_text(encoding="utf-8")).get("wallets") or []):
                upsert(
                    w.get("address", ""), w.get("cohort", "fresh"), w.get("name", ""), w.get("x_handle", ""),
                    w.get("platform", ""), safe_float(w.get("closed_pnl")), safe_int(w.get("fills")),
                    safe_int(w.get("active_days")), safe_float(w.get("fills_per_day")), "cached_roster",
                    w.get("last_active", ""), w.get("linked_parent", ""), w.get("connection_type", "")
                )
        except Exception:
            pass
    if snap_path.exists():
        try:
            sdoc = json.loads(snap_path.read_text(encoding="utf-8"))
            for k in ("sharp_kols", "fade_kols"):
                for t in sdoc.get(k) or []:
                    upsert(
                        t.get("address", ""), t.get("cohort", "sharp" if k == "sharp_kols" else "fade"),
                        t.get("display_name", ""), t.get("x_handle", ""), t.get("platform", ""),
                        safe_float(t.get("closed_pnl")), safe_int(t.get("fills")),
                        safe_int(t.get("active_days")), 0.0, "live_snapshot", now_iso
                    )
        except Exception:
            pass

    # 1. Active 20-day local classified cohorts & active SocialFi CSVs (marked active now)
    for r in read_csv_rows(base_dir / local_cfg.get("money_making_csv", "private-socialfi-meter/money_making.csv")):
        upsert(r.get("address", ""), "sharp", r.get("name", ""), r.get("x_handle", ""), r.get("socialfi_platform", ""), safe_float(r.get("closed_pnl")), safe_int(r.get("fills")), safe_int(r.get("active_days")), safe_float(r.get("fills_per_active_day")), "socialfi_profitable", now_iso)
    for r in read_csv_rows(base_dir / local_cfg.get("loss_making_csv", "private-socialfi-meter/loss_making.csv")):
        upsert(r.get("address", ""), "fade", r.get("name", ""), r.get("x_handle", ""), r.get("socialfi_platform", ""), safe_float(r.get("closed_pnl")), safe_int(r.get("fills")), safe_int(r.get("active_days")), safe_float(r.get("fills_per_active_day")), "socialfi_losing", now_iso)
    for r in read_csv_rows(base_dir / local_cfg.get("unclassified_csv", "private-socialfi-meter/unclassified.csv")):
        upsert(r.get("address", ""), "fresh", r.get("name", ""), r.get("x_handle", ""), r.get("socialfi_platform", ""), safe_float(r.get("closed_pnl")), safe_int(r.get("fills")), safe_int(r.get("active_days")), safe_float(r.get("fills_per_active_day")), "socialfi_fresh", now_iso)
    for r in read_csv_rows(base_dir / local_cfg.get("active_csv", "socialfi_traders.csv")):
        upsert(r.get("address", ""), "fresh", r.get("name", ""), r.get("x_handle", ""), r.get("socialfi_platform") or r.get("app") or "", 0.0, 0, 0, 0.0, "socialfi_active", now_iso)
    for r in read_csv_rows(base_dir / local_cfg.get("linked_evm_csv", "parts/pump-kolscan/linked_evm_deduplicated.csv")):
        upsert(r.get("address", ""), "fresh", r.get("name", ""), r.get("x_handle", ""), "KOLScan", 0.0, 0, 0, 0.0, "kolscan_linked_evm", now_iso)
    # Combined CSV enriches names/handles/platforms; wallets in explicit_inactive do NOT get marked active here
    for r in read_csv_rows(base_dir / local_cfg.get("combined_csv", "kol_traders.csv")):
        a = (r.get("address") or "").strip().lower()
        act = "" if a in explicit_inactive else now_iso
        upsert(a, "fresh", r.get("name", ""), r.get("x_handle", ""), r.get("socialfi_platform") or r.get("app") or "", 0.0, 0, 0, 0.0, "kol_traders_combined", act)
    # Inactive CSV wallets are ingested with empty active_iso so they archive cleanly unless re-activated below
    for r in read_csv_rows(base_dir / local_cfg.get("inactive_csv", "socialfi_traders_inactive.csv")):
        upsert(r.get("address", ""), "fresh", r.get("name", ""), r.get("x_handle", ""), r.get("socialfi_platform") or r.get("app") or "", 0.0, 0, 0, 0.0, "socialfi_inactive", "")

    # 2. Live Hyperliquid Leaderboard + 16 Verified Builder Archives + Public Feeds
    builders_cfg = cfg.get("hyperliquid_builders") or {}
    if not args.skip_public:
        lb_url = cfg.get("hyperliquid_leaderboard_url")
        lb_data = fetch_json(lb_url, timeout=25) if lb_url else None
        if isinstance(lb_data, dict):
            for row in lb_data.get("leaderboardRows") or []:
                addr = (row.get("ethAddress") or "").strip().lower()
                if not EVM_RE.match(addr): continue
                dname = clean_name(row.get("displayName") or "")
                all_pnl, all_vlm, recent_vlm = 0.0, 0.0, 0.0
                for win in row.get("windowPerformances") or []:
                    if isinstance(win, list) and len(win) == 2 and isinstance(win[1], dict):
                        if win[0] == "allTime": all_pnl, all_vlm = safe_float(win[1].get("pnl")), safe_float(win[1].get("vlm"))
                        elif win[0] in ("day", "week", "month"): recent_vlm = max(recent_vlm, safe_float(win[1].get("vlm")))
                if dname or all_vlm >= 50000 or addr in roster:
                    cohort = "sharp" if (all_vlm >= 25000 and all_pnl > 0) else ("fade" if (all_vlm >= 25000 and all_pnl < 0) else "fresh")
                    act = now_iso if recent_vlm > 0 else ""
                    upsert(addr, cohort, dname, "", "Hyperliquid Leaderboard", all_pnl, 10 if all_vlm >= 25000 else 0, 5 if all_vlm >= 25000 else 0, 0.0, "hl_leaderboard", act)

        days_done = set(builder_cache.get("days_done", []))
        cached_bw = builder_cache.get("wallets", {})
        tasks = []
        b_days = max(1, args.builder_days) if days_done else max(7, args.builder_days)
        for b_addr, b_plat in builders_cfg.items():
            for delta_d in range(1, b_days + 1):
                day_str = (now_dt - timedelta(days=delta_d)).strftime("%Y%m%d")
                key = f"{b_addr.lower()}:{day_str}"
                if key not in days_done:
                    tasks.append((b_addr.lower(), b_plat, day_str, key))
        if tasks:
            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
                for (b_addr, b_plat, day_str, key), users in zip(tasks, ex.map(lambda t: fetch_builder_day(t[0], t[2]), tasks)):
                    if users is not None:
                        days_done.add(key)
                        day_iso = f"{day_str[:4]}-{day_str[4:6]}-{day_str[6:8]}T23:59:59Z"
                        for u in users:
                            prev_rec = cached_bw.get(u)
                            if isinstance(prev_rec, str): prev_rec = {"platform": prev_rec, "last_active": day_iso}
                            if not prev_rec or day_iso > prev_rec.get("last_active", ""):
                                cached_bw[u] = {"platform": b_plat, "last_active": day_iso}
        builder_cache = {"days_done": sorted(days_done)[-400:], "wallets": cached_bw}
        for u, rec in cached_bw.items():
            b_plat = rec if isinstance(rec, str) else rec.get("platform", "Other SocialFi")
            b_act = now_iso if isinstance(rec, str) else rec.get("last_active", now_iso)
            upsert(u, "fresh", "", "", b_plat, 0.0, 0, 0, 0.0, "hl_builder_archive", b_act)

        for feed in cfg.get("public_feeds", []):
            if not feed.get("enabled"): continue
            raw = fetch_json(feed["url"], timeout=15)
            items = raw if isinstance(raw, list) else (raw.get("kols") or raw.get("traders") or raw.get("wallets") or raw.get("data") or []) if isinstance(raw, dict) else []
            for item in items:
                if isinstance(item, dict):
                    addr = item.get("address") or item.get("wallet") or item.get("evm") or ""
                    upsert(addr, "fresh", item.get("name") or item.get("username") or "", item.get("x_handle") or item.get("twitter") or "", feed.get("platform", "KOLScan"), 0.0, 0, 0, 0.0, feed.get("name", "public_feed"), now_iso)

    # 3. Merge Day-0 Live WS + KOL Wallet Graph Connections (all marked active)
    day0_path = STATE_DIR / "day0_wallets.json"
    day0_count = 0
    if day0_path.exists():
        d0 = json.loads(day0_path.read_text(encoding="utf-8")).get("wallets", {})
        day0_count = len(d0)
        for addr, rec in d0.items():
            upsert(addr, "fresh", "", "", rec.get("platform", "Other SocialFi"), 0.0, 0, 0, 0.0, "day0_live_ws", rec.get("discovered_at", now_iso))

    conn_path = STATE_DIR / "kol_connections.json"
    linked_subs, linked_alts = 0, 0
    if conn_path.exists():
        cdoc = json.loads(conn_path.read_text(encoding="utf-8"))
        linked_subs = cdoc.get("subaccounts", 0)
        linked_alts = cdoc.get("internal_send_alts", 0)
        for addr, rec in (cdoc.get("connections") or {}).items():
            upsert(addr, "fresh", rec.get("name", ""), rec.get("x_handle", ""), rec.get("platform", "Other SocialFi"), 0.0, 0, 0, 0.0, rec.get("connection_type", "kol_linked"), rec.get("discovered_at", now_iso), rec.get("linked_parent", ""), rec.get("connection_type", ""))

    # Mark any wallet with live open positions as active now
    for a in open_pos_addrs:
        mark_active(a, now_iso)
        if a in roster: roster[a]["last_active"] = now_iso

    # Apply cached auto-profile results + live batch profiling
    for addr, prof in profile_cache.items():
        if addr in roster:
            if prof.get("latest_fill_iso"): mark_active(addr, prof["latest_fill_iso"]); roster[addr]["last_active"] = last_active_map.get(addr, "")
            if roster[addr]["cohort"] == "fresh":
                if prof.get("cohort") == "mm_bot":
                    bots.add(addr); roster.pop(addr, None)
                    archived[addr] = {"address": addr, "reason": "mm_bot_screened", "archived_at": now_iso, "last_active": last_active_map.get(addr, "")}
                elif prof.get("cohort") in ("sharp", "fade"):
                    roster[addr]["cohort"] = prof["cohort"]
                    roster[addr]["closed_pnl"] = prof.get("closed_pnl", 0.0)
                    roster[addr]["fills"] = prof.get("fills", 0)
                    roster[addr]["active_days"] = prof.get("active_days", 0)
                    roster[addr]["fills_per_day"] = prof.get("fills_per_day", 0.0)

    fresh_candidates = [w for w in roster.values() if w["cohort"] == "fresh"]
    fresh_candidates.sort(key=lambda w: (1 if (w["x_handle"] or w["name"]) else 0, w["first_seen"]), reverse=True)
    to_profile = fresh_candidates[: max(0, args.profile_batch)]
    profiled_now, graduated_now = 0, 0
    if to_profile and not args.skip_public:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.profile_workers) as ex:
            for w, res in zip(to_profile, ex.map(lambda x: auto_profile_wallet(x["address"]), to_profile)):
                if not res: continue
                profiled_now += 1; res["profiled_at"] = now_iso; profile_cache[w["address"]] = res
                if res.get("latest_fill_iso"): mark_active(w["address"], res["latest_fill_iso"]); w["last_active"] = last_active_map.get(w["address"], "")
                if res["cohort"] == "mm_bot":
                    bots.add(w["address"]); roster.pop(w["address"], None); graduated_now += 1
                    archived[w["address"]] = {"address": w["address"], "reason": "mm_bot_screened", "platform": w["platform"], "archived_at": now_iso, "last_active": w.get("last_active", "")}
                elif res["cohort"] in ("sharp", "fade"):
                    w["cohort"], w["closed_pnl"], w["fills"], w["active_days"], w["fills_per_day"] = res["cohort"], res["closed_pnl"], res["fills"], res["active_days"], res["fills_per_day"]
                    graduated_now += 1

    # 4. AUTOMATIC DAILY PRUNING & RE-ACTIVATION (>20d inactive archived; trading again restores to active)
    active_roster = {}
    reactivated_now = 0
    newly_archived_now = 0
    for addr, entry in roster.items():
        la = last_active_map.get(addr) or entry.get("last_active") or ""
        la_dt = parse_iso(la)
        is_live_open = addr in open_pos_addrs
        is_recently_active = is_live_open or (la_dt is not None and la_dt >= cutoff_20d)
        if not is_recently_active:
            if addr not in archived: newly_archived_now += 1
            archived[addr] = {
                "address": addr, "reason": "inactive_gt_20d", "platform": entry["platform"],
                "name": entry["name"], "x_handle": entry["x_handle"],
                "archived_at": archived.get(addr, {}).get("archived_at", now_iso), "last_active": la,
            }
            continue
        # Wallet qualifies -> keep active (and restore if previously archived!)
        if addr in archived:
            archived.pop(addr, None)
            reactivated_now += 1
        entry["last_active"] = la or now_iso
        active_roster[addr] = entry

    archived_inactive_count = sum(1 for v in archived.values() if v.get("reason") == "inactive_gt_20d")

    cohort_counts, platform_counts, new_24h_by_platform = Counter(), Counter(), Counter()
    named_count, with_x_count, new_24h_total = 0, 0, 0
    for entry in active_roster.values():
        cohort_counts[entry["cohort"]] += 1
        platform_counts[entry["platform"]] += 1
        if entry["name"]: named_count += 1
        if entry["x_handle"]: with_x_count += 1
        fs_dt = parse_iso(entry["first_seen"])
        if fs_dt and fs_dt >= cutoff_24h:
            new_24h_total += 1; new_24h_by_platform[entry["platform"]] += 1

    if len(active_roster) < 100:
        print(f"[sync] ERROR: active roster too small ({len(active_roster)})", file=sys.stderr); sys.exit(1)

    stats = {
        "updated_at": now_iso,
        "total_wallets": len(active_roster),
        "active_wallets": len(active_roster),
        "archived_inactive": archived_inactive_count,
        "screened_bots": len(bots),
        "newly_archived_this_run": newly_archived_now,
        "reactivated_this_run": reactivated_now,
        "new_wallets_24h": new_24h_total,
        "new_wallets_24h_by_platform": dict(new_24h_by_platform.most_common()),
        "sharp_wallets": cohort_counts["sharp"],
        "fade_wallets": cohort_counts["fade"],
        "fresh_wallets": cohort_counts["fresh"],
        "named_kols": named_count,
        "verified_x_handles": with_x_count,
        "verified_builder_apps": len(builders_cfg),
        "day0_ws_wallets": day0_count,
        "kol_linked_subaccounts": linked_subs,
        "kol_linked_internal_alts": linked_alts,
        "auto_profiled_this_run": profiled_now,
        "graduated_this_run": graduated_now,
        "platform_breakdown": dict(platform_counts.most_common()),
        "top_platforms": platform_counts.most_common(12),
    }
    atomic_write_json(first_seen_path, first_seen_map)
    atomic_write_json(last_active_path, last_active_map)
    atomic_write_json(archived_path, {"updated_at": now_iso, "total_archived": len(archived), "inactive_gt_20d": archived_inactive_count, "mm_bots": len(bots), "wallets": archived})
    atomic_write_json(profile_cache_path, profile_cache)
    atomic_write_json(builder_cache_path, builder_cache)
    atomic_write_json(STATE_DIR / "socialfi_roster.json", {"updated_at": now_iso, "stats": stats, "wallets": list(active_roster.values())})
    atomic_write_json(DATA_DIR / "roster_stats.json", stats)
    print(f"[sync] OK: {len(active_roster)} active wallets (+{new_24h_total} new 24h) | archived_inactive={archived_inactive_count} (+{newly_archived_now} pruned, {reactivated_now} reactivated) | bots={len(bots)} | {cohort_counts['sharp']} sharp, {cohort_counts['fade']} fade, {cohort_counts['fresh']} fresh")

if __name__ == "__main__":
    main()