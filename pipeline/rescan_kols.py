#!/usr/bin/env python3
"""
perpKOLscan — Daily Hyperliquid SocialFi & KOL Position Rescan Pipeline
Computes Sharp vs Losing KOL Divergence Meter, Entry-Price & Chasing Check,
Liquidation/Pain Clusters, Fresh Moves/Bias Flips, and Follow vs Fade Screeners.
"""
import argparse, concurrent.futures, json, math, os, sys, time, urllib.error, urllib.request
from collections import defaultdict
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE_DIR = ROOT / "pipeline" / "state"
DATA_DIR = ROOT / "data"
HL_INFO_URL = "https://api.hyperliquid.xyz/info"
IST = timezone(timedelta(hours=5, minutes=30))
DUST_USD = 250.0
MAJOR_COINS_ORDER = ["BTC", "ETH", "SOL", "HYPE", "XRP", "DOGE", "SUI", "PUMP", "BNB", "ARB", "AVAX", "LINK", "AAVE", "OP", "WIF", "PEPE"]

def hl_post(payload: dict, timeout: int = 12, retries: int = 4):
    body = json.dumps(payload).encode("utf-8")
    for attempt in range(retries + 1):
        req = urllib.request.Request(HL_INFO_URL, data=body, headers={"Content-Type": "application/json", "User-Agent": "perpKOLscan/2.0"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if payload.get("type") in ("allMids", "metaAndAssetCtxs"):
                print(f"[rescan] {payload['type']} attempt {attempt + 1} failed: HTTP {e.code}", file=sys.stderr)
            if e.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(min(8.0, (0.7 * (2 ** attempt)) + random.uniform(0.05, 0.35)))
                continue
            return None
        except Exception as e:
            if payload.get("type") in ("allMids", "metaAndAssetCtxs"):
                print(f"[rescan] {payload['type']} attempt {attempt + 1} failed: {type(e).__name__}: {e}", file=sys.stderr)
            if attempt < retries:
                time.sleep(min(8.0, (0.5 * (2 ** attempt)) + random.uniform(0.05, 0.35)))
                continue
            return None
    return None

def safe_float(val, default=0.0) -> float:
    try: return float(val)
    except (TypeError, ValueError): return default

def atomic_write_json(path: Path, payload: dict, compact: bool = False):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        if compact:
            json.dump(payload, f, separators=(",", ":"))
        else:
            json.dump(payload, f, indent=2)
    os.replace(tmp, path)

def fmt_ist(iso_utc: str) -> str:
    try:
        dt = datetime.strptime(iso_utc, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        return dt.astimezone(IST).strftime("%d %b %Y, %I:%M %p IST")
    except Exception:
        return iso_utc

def write_health(status: str, now_iso: str, elapsed: float, wallets_universe: int, wallets_scanned: int, active_traders: int, error_msg: str | None = None):
    health_path = DATA_DIR / "health.json"
    prev = {}
    if health_path.exists():
        try:
            prev = json.loads(health_path.read_text(encoding="utf-8"))
        except Exception:
            prev = {}
    if status == "ok":
        last_success_at = now_iso
        consecutive_failures = 0
    else:
        last_success_at = prev.get("last_success_at") or now_iso
        consecutive_failures = int(prev.get("consecutive_failures") or 0) + 1
    payload = {
        "status": status,
        "last_run_at": now_iso,
        "last_run_ist": fmt_ist(now_iso),
        "last_success_at": last_success_at,
        "last_success_ist": fmt_ist(last_success_at),
        "source": os.environ.get("REFRESH_SOURCE", "github-actions"),
        "schedule": "every 10 minutes",
        "scan_duration_sec": elapsed,
        "wallets_in_universe": wallets_universe,
        "wallets_scanned": wallets_scanned,
        "active_traders": active_traders,
        "consecutive_failures": consecutive_failures,
        "last_error": error_msg,
    }
    atomic_write_json(health_path, payload)

def select_scan_targets(wallets: list, limit: int, full_rescan: bool, prev_path: Path, cursor_path: Path) -> list:
    classified = [w for w in wallets if w["cohort"] in ("sharp", "fade")]
    if full_rescan or limit <= 0 or len(classified) <= limit:
        return classified
    by_addr = {w["address"]: w for w in classified}

    # 1. Always scan wallets that held open positions in the previous snapshot
    active_addrs = set()
    if prev_path.exists():
        try:
            for key in (json.loads(prev_path.read_text(encoding="utf-8")).get("positions") or {}).keys():
                a = key.split(":", 1)[0].lower()
                if a in by_addr:
                    active_addrs.add(a)
        except Exception:
            pass
    snap_path = DATA_DIR / "kol_snapshot.json"
    if snap_path.exists():
        try:
            sdoc = json.loads(snap_path.read_text(encoding="utf-8"))
            for k in ("sharp_kols", "fade_kols"):
                for t in sdoc.get(k) or []:
                    a = (t.get("address") or "").lower()
                    if a in by_addr:
                        active_addrs.add(a)
        except Exception:
            pass

    selected = [by_addr[a] for a in active_addrs]
    selected.sort(key=lambda w: (w.get("active_days", 0), abs(w.get("closed_pnl", 0))), reverse=True)
    if len(selected) >= limit:
        return selected[:limit]
    chosen = {w["address"] for w in selected}

    # 2. Fill 70% of remaining budget with top named sharp/fade KOLs, 30% with rotating slice
    rem_budget = limit - len(selected)
    named = [w for w in classified if w["address"] not in chosen and (w.get("x_handle") or w.get("name"))]
    named.sort(key=lambda w: (1 if w.get("x_handle") else 0, w.get("active_days", 0), abs(w.get("closed_pnl", 0))), reverse=True)
    named_quota = min(len(named), int(rem_budget * 0.70))
    for w in named[:named_quota]:
        selected.append(w)
        chosen.add(w["address"])

    # 3. Rotating cursor across all remaining classified wallets so full universe stays fresh
    rot_budget = limit - len(selected)
    pool = [w for w in classified if w["address"] not in chosen]
    if rot_budget > 0 and pool:
        pool.sort(key=lambda w: w["address"])
        cursor = 0
        if cursor_path.exists():
            try:
                cursor = int(json.loads(cursor_path.read_text(encoding="utf-8")).get("cursor", 0)) % len(pool)
            except Exception:
                cursor = 0
        rot = pool[cursor:cursor + rot_budget]
        if len(rot) < rot_budget:
            rot += pool[:rot_budget - len(rot)]
        next_cursor = (cursor + len(rot)) % len(pool)
        atomic_write_json(cursor_path, {"cursor": next_cursor, "pool_size": len(pool)})
        selected.extend(rot)
    return selected[:limit]

def scan_wallet(w: dict, mids: dict):
    data = hl_post({"type": "clearinghouseState", "user": w["address"]})
    if not data or not isinstance(data, dict): return None
    margin = data.get("marginSummary") or {}
    account_value = safe_float(margin.get("accountValue"))
    positions = []
    net_signed_usd = 0.0
    total_unrealized = 0.0
    for item in data.get("assetPositions") or []:
        p = item.get("position") or {}
        szi = safe_float(p.get("szi"))
        if abs(szi) == 0: continue
        coin = str(p.get("coin") or "").strip()
        if not coin: continue
        entry_px = safe_float(p.get("entryPx"))
        mark_px = mids.get(coin) or (abs(safe_float(p.get("positionValue"))) / abs(szi) if abs(szi) > 0 else entry_px)
        pos_val = abs(safe_float(p.get("positionValue"))) or abs(szi * mark_px)
        if pos_val < DUST_USD: continue
        side = "LONG" if szi > 0 else "SHORT"
        liq_raw = p.get("liquidationPx")
        liq_px = safe_float(liq_raw, 0.0) if liq_raw not in (None, "", "null") else None
        if liq_px is not None and liq_px <= 0: liq_px = None
        lev_obj = p.get("leverage") or {}
        leverage = safe_float(lev_obj.get("value") if isinstance(lev_obj, dict) else lev_obj, 1.0)
        upnl = safe_float(p.get("unrealizedPnl"))
        margin_used = safe_float(p.get("marginUsed"))
        roe_pct = (upnl / margin_used * 100.0) if margin_used > 0 else 0.0
        dist_liq_pct = round(abs(mark_px - liq_px) / mark_px * 100.0, 2) if (liq_px and mark_px > 0) else None
        positions.append({
            "coin": coin, "side": side, "size_usd": round(pos_val, 2),
            "entry_px": round(entry_px, 6), "mark_px": round(mark_px, 6),
            "liq_px": round(liq_px, 6) if liq_px else None, "dist_to_liq_pct": dist_liq_pct,
            "leverage": round(leverage, 1), "unrealized_pnl": round(upnl, 2), "roe_pct": round(roe_pct, 1),
        })
        net_signed_usd += pos_val if side == "LONG" else -pos_val
        total_unrealized += upnl
    if not positions: return None
    positions.sort(key=lambda x: -x["size_usd"])
    total_open_usd = sum(p["size_usd"] for p in positions)
    bias = "LONG" if net_signed_usd > total_open_usd * 0.15 else ("SHORT" if net_signed_usd < -total_open_usd * 0.15 else "HEDGED")
    display_name = w.get("name") or w.get("x_handle") or f"{w['address'][:6]}...{w['address'][-4:]}"
    return {
        "address": w["address"], "display_name": display_name, "x_handle": w.get("x_handle") or "",
        "platform": w.get("platform") or "SocialFi", "cohort": w["cohort"],
        "closed_pnl": round(w.get("closed_pnl", 0.0), 2), "fills": w.get("fills", 0),
        "active_days": w.get("active_days", 0), "account_value": round(account_value, 2),
        "total_open_usd": round(total_open_usd, 2), "net_signed_usd": round(net_signed_usd, 2),
        "bias": bias, "unrealized_pnl": round(total_unrealized, 2),
        "position_count": len(positions), "positions": positions,
    }

def build_coin_analytics(active_traders: list, mids: dict) -> list:
    by_coin = defaultdict(lambda: {
        "sharp_long_usd": 0.0, "sharp_short_usd": 0.0, "sharp_long_n": 0, "sharp_short_n": 0,
        "fade_long_usd": 0.0, "fade_short_usd": 0.0, "fade_long_n": 0, "fade_short_n": 0,
        "sharp_long_entries": [], "sharp_short_entries": [],
        "liq_longs": [], "liq_shorts": [], "top_positions": [],
    })
    for t in active_traders:
        cohort = t["cohort"]
        for p in t["positions"]:
            b = by_coin[p["coin"]]
            usd = p["size_usd"]
            if cohort == "sharp":
                if p["side"] == "LONG":
                    b["sharp_long_usd"] += usd; b["sharp_long_n"] += 1
                    if p["entry_px"] > 0: b["sharp_long_entries"].append((p["entry_px"], usd))
                else:
                    b["sharp_short_usd"] += usd; b["sharp_short_n"] += 1
                    if p["entry_px"] > 0: b["sharp_short_entries"].append((p["entry_px"], usd))
            else:
                if p["side"] == "LONG": b["fade_long_usd"] += usd; b["fade_long_n"] += 1
                else: b["fade_short_usd"] += usd; b["fade_short_n"] += 1
            if p["liq_px"] and p["liq_px"] > 0:
                rec = {"liq_px": p["liq_px"], "usd": usd, "cohort": cohort, "trader": t["display_name"]}
                (b["liq_longs"] if p["side"] == "LONG" else b["liq_shorts"]).append(rec)
            b["top_positions"].append({
                "trader": t["display_name"], "x_handle": t["x_handle"], "address": t["address"],
                "cohort": cohort, "side": p["side"], "size_usd": usd, "entry_px": p["entry_px"],
                "liq_px": p["liq_px"], "leverage": p["leverage"], "unrealized_pnl": p["unrealized_pnl"],
            })
    coins_out = []
    for coin, b in by_coin.items():
        sharp_total = b["sharp_long_usd"] + b["sharp_short_usd"]
        fade_total = b["fade_long_usd"] + b["fade_short_usd"]
        total_usd = sharp_total + fade_total
        sharp_n = b["sharp_long_n"] + b["sharp_short_n"]
        fade_n = b["fade_long_n"] + b["fade_short_n"]
        total_n = sharp_n + fade_n
        if total_n < 3 or total_usd < 5000: continue
        mark_px = mids.get(coin) or 0.0
        sharp_long_pct = round((b["sharp_long_usd"] / sharp_total * 100.0), 1) if sharp_total > 0 else 50.0
        fade_long_pct = round((b["fade_long_usd"] / fade_total * 100.0), 1) if fade_total > 0 else 50.0
        divergence_pts = round(sharp_long_pct - fade_long_pct, 1)
        sharp_side = "LONG" if sharp_long_pct >= 62 else ("SHORT" if sharp_long_pct <= 38 else "SPLIT")
        fade_side = "LONG" if fade_long_pct >= 65 else ("SHORT" if fade_long_pct <= 35 else "SPLIT")
        if sharp_n >= 3 and fade_n >= 2 and abs(divergence_pts) >= 22 and fade_side != "SPLIT" and sharp_side != fade_side:
            verdict = "FADE CROWDED KOLs"
            action_side = "SHORT" if fade_side == "LONG" else "LONG"
            fp = fade_long_pct if fade_side == "LONG" else round(100 - fade_long_pct, 1)
            verdict_reason = f"Losing KOLs are {fp}% {fade_side} while Sharp KOLs diverge ({sharp_long_pct}% long)."
        elif sharp_n >= 3 and sharp_side != "SPLIT":
            verdict = "SMART KOLs ALIGNED"
            action_side = sharp_side
            sp = sharp_long_pct if sharp_side == "LONG" else round(100 - sharp_long_pct, 1)
            verdict_reason = f"Profitable KOLs lean {sp}% {sharp_side} across {sharp_n} active wallets."
        else:
            verdict = "NO EDGE — WAIT"
            action_side = "WAIT"
            verdict_reason = f"Sharp KOLs ({sharp_long_pct}% long) and Losing KOLs ({fade_long_pct}% long) show no clean divergence."
        dominant_entries = b["sharp_long_entries"] if sharp_long_pct >= 50 else b["sharp_short_entries"]
        dominant_side = "LONG" if sharp_long_pct >= 50 else "SHORT"
        sharp_avg_entry, chase_pct, chase_status = None, None, "NO SHARP DATA"
        if dominant_entries and mark_px > 0:
            u_sum = sum(u for _, u in dominant_entries)
            if u_sum > 0:
                sharp_avg_entry = round(sum(px * u for px, u in dominant_entries) / u_sum, 6)
                chase_pct = round(((mark_px - sharp_avg_entry) if dominant_side == "LONG" else (sharp_avg_entry - mark_px)) / sharp_avg_entry * 100.0, 2)
                chase_status = "BETTER ENTRY NOW" if chase_pct <= -1.0 else ("NEAR SHARP ENTRY" if chase_pct <= 2.5 else "CHASING — RAN")
        def build_liq_zones(items, is_long_flush):
            if not items or mark_px <= 0: return []
            step = max(mark_px * 0.03, 1e-6)
            buckets = defaultdict(lambda: {"usd": 0.0, "count": 0, "sharp_usd": 0.0, "fade_usd": 0.0})
            for it in items:
                lpx = it["liq_px"]
                pd = (mark_px - lpx) / mark_px * 100.0 if is_long_flush else (lpx - mark_px) / mark_px * 100.0
                if pd < 0 or pd > 45.0: continue
                idx = math.floor(lpx / step)
                key = (round(idx * step, 6), round((idx + 1) * step, 6))
                buckets[key]["usd"] += it["usd"]; buckets[key]["count"] += 1
                buckets[key]["sharp_usd" if it["cohort"] == "sharp" else "fade_usd"] += it["usd"]
            zones = []
            for (lo, hi), v in buckets.items():
                mid = (lo + hi) / 2.0
                zones.append({"price_low": lo, "price_high": hi, "price_mid": round(mid, 6), "dist_pct": round(abs(mark_px - mid) / mark_px * 100.0, 1), "usd_at_risk": round(v["usd"], 2), "trader_count": v["count"], "sharp_usd": round(v["sharp_usd"], 2), "fade_usd": round(v["fade_usd"], 2)})
            zones.sort(key=lambda z: -z["usd_at_risk"])
            return zones[:5]
        coins_out.append({
            "coin": coin, "mark_px": round(mark_px, 6), "verdict": verdict, "action_side": action_side,
            "verdict_reason": verdict_reason, "divergence_pts": divergence_pts,
            "sharp": {"long_usd": round(b["sharp_long_usd"], 2), "short_usd": round(b["sharp_short_usd"], 2), "total_usd": round(sharp_total, 2), "long_count": b["sharp_long_n"], "short_count": b["sharp_short_n"], "long_pct": sharp_long_pct, "dominant_side": dominant_side, "avg_entry_px": sharp_avg_entry, "chase_pct": chase_pct, "chase_status": chase_status},
            "fade": {"long_usd": round(b["fade_long_usd"], 2), "short_usd": round(b["fade_short_usd"], 2), "total_usd": round(fade_total, 2), "long_count": b["fade_long_n"], "short_count": b["fade_short_n"], "long_pct": fade_long_pct},
            "total_usd": round(total_usd, 2), "total_traders": total_n,
            "liq_clusters": {"long_flush_zones": build_liq_zones(b["liq_longs"], True), "short_squeeze_zones": build_liq_zones(b["liq_shorts"], False), "total_long_liq_usd": round(sum(x["usd"] for x in b["liq_longs"]), 2), "total_short_liq_usd": round(sum(x["usd"] for x in b["liq_shorts"]), 2)},
            "top_positions": sorted(b["top_positions"], key=lambda x: -x["size_usd"])[:8],
        })
    coins_out.sort(key=lambda c: (0 if (c["coin"] in MAJOR_COINS_ORDER and c["total_traders"] >= 4) else 1, -c["total_usd"]))
    return coins_out[:24]

def compute_fresh_moves(active_traders: list, prev_path: Path, now_iso: str):
    curr_map = {}
    for t in active_traders:
        for p in t["positions"]:
            key = f"{t['address']}:{p['coin']}"
            curr_map[key] = {"address": t["address"], "display_name": t["display_name"], "x_handle": t["x_handle"], "cohort": t["cohort"], "coin": p["coin"], "side": p["side"], "size_usd": p["size_usd"], "entry_px": p["entry_px"], "leverage": p["leverage"]}
    has_prior = prev_path.exists()
    moves = []
    if has_prior:
        try: prev_map = json.loads(prev_path.read_text(encoding="utf-8")).get("positions", {})
        except Exception: prev_map, has_prior = {}, False
        if has_prior:
            for key, cur in curr_map.items():
                prev = prev_map.get(key)
                if not prev and cur["size_usd"] >= 2500:
                    moves.append({"type": "NEW_OPEN", "detected_at": now_iso, **cur, "delta_usd": cur["size_usd"]})
                elif prev and prev["side"] != cur["side"]:
                    moves.append({"type": "BIAS_FLIP", "detected_at": now_iso, **cur, "prev_side": prev["side"], "delta_usd": cur["size_usd"]})
                elif prev and cur["size_usd"] >= prev["size_usd"] * 1.35 and (cur["size_usd"] - prev["size_usd"]) >= 3000:
                    moves.append({"type": "SIZE_UP", "detected_at": now_iso, **cur, "delta_usd": round(cur["size_usd"] - prev["size_usd"], 2)})
            for key, prev in prev_map.items():
                if key not in curr_map and prev.get("size_usd", 0) >= 3000:
                    moves.append({"type": "CLOSED", "detected_at": now_iso, **prev, "delta_usd": -prev["size_usd"]})
            moves.sort(key=lambda m: -abs(m.get("delta_usd", 0)))
    atomic_write_json(prev_path, {"updated_at": now_iso, "positions": curr_map})
    return moves[:40], has_prior

def fetch_market_prices():
    """Get current prices, using Hyperliquid market metadata if allMids fails."""
    mids = hl_post({"type": "allMids"}, timeout=15, retries=2)
    if isinstance(mids, dict) and mids:
        return mids
    print("[rescan] allMids unavailable; trying metaAndAssetCtxs", file=sys.stderr)
    fallback = hl_post({"type": "metaAndAssetCtxs"}, timeout=15, retries=2)
    prices = {}
    try:
        universe = fallback[0]["universe"]
        contexts = fallback[1]
        if len(universe) != len(contexts):
            raise ValueError("Market metadata and prices differ in length")
        for asset, ctx in zip(universe, contexts):
            value = ctx.get("midPx") or ctx.get("markPx")
            price = safe_float(value)
            if math.isfinite(price) and price > 0:
                prices[asset["name"]] = str(value)
    except (TypeError, KeyError, IndexError, AttributeError, ValueError):
        prices = {}
    if prices:
        print(f"[rescan] Using fallback prices for {len(prices)} markets", file=sys.stderr)
        return prices
    return None


def main():
    parser = argparse.ArgumentParser(description="Rescan live Hyperliquid positions for SocialFi & KOL wallets")
    parser.add_argument("--limit", type=int, default=2000)
    parser.add_argument("--full-rescan", action="store_true")
    parser.add_argument("--workers", type=int, default=10)
    args = parser.parse_args()
    roster_path = STATE_DIR / "socialfi_roster.json"
    if not roster_path.exists():
        print("[rescan] ERROR: socialfi_roster.json missing.", file=sys.stderr); sys.exit(1)
    roster_doc = json.loads(roster_path.read_text(encoding="utf-8"))
    wallets, roster_stats = roster_doc.get("wallets", []), roster_doc.get("stats", {})
    t0 = time.time()
    mids_raw = fetch_market_prices()
    if not mids_raw or not isinstance(mids_raw, dict):
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        write_health("degraded", now_iso, round(time.time() - t0, 1), roster_stats.get("total_wallets", len(wallets)), 0, 0, "failed to fetch Hyperliquid allMids")
        print("[rescan] ERROR: failed to fetch Hyperliquid allMids; keeping last-good snapshot.", file=sys.stderr); sys.exit(1)
    mids = {k: safe_float(v) for k, v in mids_raw.items()}
    targets = select_scan_targets(wallets, args.limit, args.full_rescan, STATE_DIR / "prev_positions.json", STATE_DIR / "scan_cursor.json")
    print(f"[rescan] Scanning {len(targets)} SocialFi/KOL wallets (workers={args.workers}, full={args.full_rescan})...")
    active_traders = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        for res in ex.map(lambda w: scan_wallet(w, mids), targets):
            if res: active_traders.append(res)
    elapsed = round(time.time() - t0, 1)
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if len(active_traders) < 10:
        write_health("degraded", now_iso, elapsed, roster_stats.get("total_wallets", len(wallets)), len(targets), len(active_traders), f"only {len(active_traders)} active traders returned")
        print(f"[rescan] ERROR: only {len(active_traders)} active traders returned; keeping last-good snapshot.", file=sys.stderr); sys.exit(1)
    coins = build_coin_analytics(active_traders, mids)
    fresh_moves, has_prior_delta = compute_fresh_moves(active_traders, STATE_DIR / "prev_positions.json", now_iso)
    all_positions = []
    for t in active_traders:
        for p in t["positions"]:
            all_positions.append({"display_name": t["display_name"], "x_handle": t["x_handle"], "address": t["address"], "cohort": t["cohort"], "closed_pnl": t["closed_pnl"], **p})
    all_positions.sort(key=lambda x: -x["size_usd"])
    sharp_kols = sorted([t for t in active_traders if t["cohort"] == "sharp"], key=lambda x: (-x["total_open_usd"], -x["closed_pnl"]))
    fade_kols = sorted([t for t in active_traders if t["cohort"] == "fade"], key=lambda x: (-x["total_open_usd"], x["closed_pnl"]))
    total_open_usd = round(sum(t["total_open_usd"] for t in active_traders), 2)
    sharp_open_usd = round(sum(t["total_open_usd"] for t in sharp_kols), 2)
    fade_open_usd = round(sum(t["total_open_usd"] for t in fade_kols), 2)
    meta = {
        "updated_at": now_iso, "scan_duration_sec": elapsed,
        "wallets_in_universe": roster_stats.get("total_wallets", len(wallets)),
        "wallets_scanned": len(targets), "active_traders_with_positions": len(active_traders),
        "active_sharp_traders": len(sharp_kols), "active_fade_traders": len(fade_kols),
        "total_open_notional_usd": total_open_usd, "sharp_open_notional_usd": sharp_open_usd,
        "fade_open_notional_usd": fade_open_usd, "coins_tracked": len(coins),
        "has_prior_delta": has_prior_delta, "fresh_moves_count": len(fresh_moves),
        "roster_stats": roster_stats,
    }
    snapshot = {"meta": meta, "coins": coins, "fresh_moves": fresh_moves, "top_conviction_positions": all_positions[:30], "sharp_kols": sharp_kols[:120], "fade_kols": fade_kols[:120]}
    meter_only = {"updated_at": now_iso, "active_traders": len(active_traders), "total_open_notional_usd": total_open_usd, "coins": [{"coin": c["coin"], "mark_px": c["mark_px"], "verdict": c["verdict"], "action_side": c["action_side"], "divergence_pts": c["divergence_pts"], "sharp_long_pct": c["sharp"]["long_pct"], "fade_long_pct": c["fade"]["long_pct"], "sharp_avg_entry_px": c["sharp"]["avg_entry_px"], "chase_pct": c["sharp"]["chase_pct"], "chase_status": c["sharp"]["chase_status"], "total_usd": c["total_usd"]} for c in coins]}
    atomic_write_json(DATA_DIR / "kol_snapshot.json", snapshot, compact=True)
    atomic_write_json(DATA_DIR / "meter.json", meter_only)
    atomic_write_json(DATA_DIR / "meta.json", meta)
    write_health("ok", now_iso, elapsed, roster_stats.get("total_wallets", len(wallets)), len(targets), len(active_traders), None)
    print(f"[rescan] OK in {elapsed}s: {len(active_traders)} active KOLs ({len(sharp_kols)} sharp, {len(fade_kols)} fade), ${total_open_usd:,.0f} open notional across {len(coins)} coins")

if __name__ == "__main__":
    main()