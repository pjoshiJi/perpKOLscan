#!/usr/bin/env python3
"""
perpKOLscan — Automatic README Live Scan Stats Updater
Refreshes the <!-- LIVE_STATS_START --> ... <!-- LIVE_STATS_END --> section
in README.md directly from data/meta.json, data/roster_stats.json, and data/meter.json.
"""
import json, re, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README_PATH = ROOT / "README.md"
DATA_DIR = ROOT / "data"
IST = timezone(timedelta(hours=5, minutes=30))
START_MARK = "<!-- LIVE_STATS_START -->"
END_MARK = "<!-- LIVE_STATS_END -->"

def fmt_usd(val: float) -> str:
    a = abs(val)
    if a >= 1_000_000: return f"${val/1_000_000:.2f}M"
    if a >= 1_000: return f"${val/1_000:.1f}K"
    return f"${val:,.0f}"

def main():
    meta_p = DATA_DIR / "meta.json"
    roster_p = DATA_DIR / "roster_stats.json"
    meter_p = DATA_DIR / "meter.json"
    if not (meta_p.exists() and roster_p.exists() and meter_p.exists()):
        print("[readme] ERROR: missing data JSON files", file=sys.stderr)
        sys.exit(1)

    meta = json.loads(meta_p.read_text(encoding="utf-8"))
    roster = json.loads(roster_p.read_text(encoding="utf-8"))
    meter = json.loads(meter_p.read_text(encoding="utf-8"))

    utc_str = meta.get("updated_at", "")
    try:
        dt_utc = datetime.strptime(utc_str, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        ist_str = dt_utc.astimezone(IST).strftime("%Y-%m-%d %I:%M %p IST")
        utc_clean = dt_utc.strftime("%Y-%m-%d %H:%M UTC")
    except Exception:
        utc_clean, ist_str = utc_str, utc_str

    plat_items = roster.get("top_platforms") or list((roster.get("platform_breakdown") or {}).items())
    plat_summary = " · ".join(f"**{k}:** {v:,}" for k, v in plat_items[:6])

    top_coins = (meter.get("coins") or [])[:6]
    coin_rows = []
    for c in top_coins:
        coin_rows.append(f"| **{c['coin']}** | `${c['mark_px']:,.4g}` | **{c['verdict']}** (`{c['action_side']}`) | {c['sharp_long_pct']}% L | {c['fade_long_pct']}% L | `{c['chase_status']}` | {fmt_usd(c['total_usd'])} |")

    block = "\n".join([
        START_MARK,
        f"*Latest verified rescan: `{utc_clean}` (`{ist_str}`)*",
        "",
        "| Metric | Value |",
        "| :--- | ---: |",
        f"| **Total SocialFi & KOL Wallets** | **{roster.get('total_wallets', 0):,}** (`+{roster.get('new_wallets_24h', 0):,}` new in 24h) |",
        f"| **Identity Profile** | **{roster.get('named_kols', 0):,}** named perps traders · **{roster.get('verified_x_handles', 0):,}** X handles |",
        f"| **Trader Cohort Profile** | **{roster.get('sharp_wallets', 0):,}** Sharp · **{roster.get('fade_wallets', 0):,}** Fade · **{roster.get('fresh_wallets', 0):,}** Fresh · **{roster.get('screened_bots', 0):,}** MM/bots screened |",
        f"| **Active Wallets with Open Perps** | **{meta.get('active_traders_with_positions', 0):,}** live traders ({meta.get('active_sharp_traders', 0):,} Sharp / {meta.get('active_fade_traders', 0):,} Fade) |",
        f"| **Live Open Notional Tracked** | **{fmt_usd(meta.get('total_open_notional_usd', 0))}** ({fmt_usd(meta.get('sharp_open_notional_usd', 0))} Sharp · {fmt_usd(meta.get('fade_open_notional_usd', 0))} Fade) across **{meta.get('coins_tracked', 0)}** coins |",
        "",
        f"**Platform Profiles:** {plat_summary}",
        "",
        "### Top Live Divergence Verdicts",
        "| Coin | Mark | Verdict | Sharp %L | Fade %L | Entry Check | Open USD |",
        "| :--- | ---: | :--- | ---: | ---: | :--- | ---: |",
        *coin_rows,
        END_MARK,
    ])

    text = README_PATH.read_text(encoding="utf-8")
    if START_MARK not in text or END_MARK not in text:
        print("[readme] ERROR: markers not found in README.md", file=sys.stderr)
        sys.exit(1)
    updated = re.sub(rf"{re.escape(START_MARK)}.*?{re.escape(END_MARK)}", block, text, flags=re.S)
    if updated != text:
        README_PATH.write_text(updated, encoding="utf-8")
        print("[readme] OK: README.md live stats refreshed")
    else:
        print("[readme] OK: README.md already up to date")

if __name__ == "__main__":
    main()