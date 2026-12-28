#!/usr/bin/env python3
"""
perpKOLscan — KOL Wallet Graph Connection Discovery
Discovers newly created sub-accounts and linked alt wallets from known named KOLs:
  1. Hyperliquid subAccounts API -> tags "{KOL} (Sub)" inheriting master handle/platform
  2. Hyperliquid userNonFundingLedgerUpdates (send / internalTransfer / subAccountTransfer)
     -> tags "{KOL} (Linked)" when a named KOL funds a peer wallet internally (>= $100 USDC)
Uses a persistent rolling cursor so every 15-min run stays strictly rate-limit safe.
"""
import argparse, concurrent.futures, json, os, re, sys, time, urllib.error, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE_DIR = ROOT / "pipeline" / "state"
HL_INFO_URL = "https://api.hyperliquid.xyz/info"
EVM_RE = re.compile(r"^0x[a-fA-F0-9]{40}$")

# Exclude zero / bridge / known system addresses from alt-wallet attribution
SYSTEM_ADDRS = {
    "0x0000000000000000000000000000000000000000",
    "0x2df1c51e09aecf9cacb7bc98cb1742757f163df7",
    "0x2000000000000000000000000000000000000000",
    "0x2222222222222222222222222222222222222222",
}

def hl_post(payload: dict, timeout: int = 10, retries: int = 2):
    body = json.dumps(payload).encode("utf-8")
    for attempt in range(retries + 1):
        req = urllib.request.Request(HL_INFO_URL, data=body, headers={"Content-Type": "application/json", "User-Agent": "perpKOLscan/1.2"})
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

def safe_float(val, default=0.0) -> float:
    try: return float(val)
    except (TypeError, ValueError): return default

def atomic_write_json(path: Path, payload: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    os.replace(tmp, path)

def inspect_kol(w: dict) -> list:
    addr = w["address"].lower()
    base_name = (w.get("name") or w.get("x_handle") or addr[:8]).strip()
    xh = w.get("x_handle") or ""
    plat = w.get("platform") or "Other SocialFi"
    found = []

    # 1. Hyperliquid subAccounts
    subs = hl_post({"type": "subAccounts", "user": addr})
    if isinstance(subs, list):
        for s in subs:
            if not isinstance(s, dict): continue
            sub_addr = (s.get("subAccountUser") or "").strip().lower()
            sub_name = (s.get("name") or "").strip()
            if EVM_RE.match(sub_addr) and sub_addr != addr and sub_addr not in SYSTEM_ADDRS:
                label = f"{base_name} ({sub_name})" if sub_name else f"{base_name} (Sub)"
                found.append({
                    "address": sub_addr, "name": label[:48], "x_handle": xh,
                    "platform": plat, "linked_parent": addr, "parent_name": base_name,
                    "connection_type": "hl_subaccount",
                })

    # 2. Hyperliquid internal USDC sends / transfers
    ledger = hl_post({"type": "userNonFundingLedgerUpdates", "user": addr, "startTime": 0})
    if isinstance(ledger, list):
        peer_totals = {}
        for ev in ledger:
            delta = ev.get("delta") if isinstance(ev, dict) else None
            if not isinstance(delta, dict): continue
            dtype = delta.get("type")
            if dtype not in ("send", "internalTransfer", "subAccountTransfer"): continue
            usdc = safe_float(delta.get("usdc") or delta.get("amount"))
            if usdc < 100.0: continue
            src = (delta.get("user") or delta.get("source") or "").strip().lower()
            dst = (delta.get("destination") or "").strip().lower()
            if src == addr and EVM_RE.match(dst) and dst != addr and dst not in SYSTEM_ADDRS:
                peer_totals[dst] = peer_totals.get(dst, 0.0) + usdc
        # Skip high-fanout payout/airdrop routers (> 10 distinct recipients)
        if 0 < len(peer_totals) <= 10:
            for peer, total_usdc in sorted(peer_totals.items(), key=lambda x: -x[1])[:5]:
                found.append({
                    "address": peer, "name": f"{base_name} (Linked)"[:48], "x_handle": xh,
                    "platform": plat, "linked_parent": addr, "parent_name": base_name,
                    "connection_type": "hl_internal_send", "transferred_usdc": round(total_usdc, 2),
                })
    return found

def main():
    parser = argparse.ArgumentParser(description="Discover KOL sub-accounts and internal-transfer linked alt wallets")
    parser.add_argument("--batch", type=int, default=40, help="Named KOLs to scan per run")
    parser.add_argument("--workers", type=int, default=5)
    args = parser.parse_args()

    roster_path = STATE_DIR / "socialfi_roster.json"
    if not roster_path.exists():
        print("[connections] roster missing, skipping")
        return

    wallets = json.loads(roster_path.read_text(encoding="utf-8")).get("wallets", [])
    # Prioritize named KOLs with X handles or top Sharp/Fade named traders
    named_kols = [w for w in wallets if (w.get("x_handle") or w.get("name")) and w.get("cohort") in ("sharp", "fade")]
    named_kols.sort(key=lambda w: (1 if w.get("x_handle") else 0, abs(w.get("closed_pnl", 0))), reverse=True)

    conn_path = STATE_DIR / "kol_connections.json"
    cursor_path = STATE_DIR / "connections_cursor.json"
    existing_doc = json.loads(conn_path.read_text(encoding="utf-8")) if conn_path.exists() else {"connections": {}}
    connections = existing_doc.get("connections", {})
    cursor = json.loads(cursor_path.read_text(encoding="utf-8")).get("offset", 0) if cursor_path.exists() else 0
    if cursor >= len(named_kols): cursor = 0

    batch = named_kols[cursor : cursor + args.batch]
    next_cursor = (cursor + len(batch)) % max(1, len(named_kols))
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    new_subs, new_sends = 0, 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        for items in ex.map(inspect_kol, batch):
            for it in items:
                a = it["address"]
                if a not in connections:
                    it["discovered_at"] = now_iso
                    connections[a] = it
                    if it["connection_type"] == "hl_subaccount": new_subs += 1
                    else: new_sends += 1

    total_subs = sum(1 for v in connections.values() if v.get("connection_type") == "hl_subaccount")
    total_sends = sum(1 for v in connections.values() if v.get("connection_type") == "hl_internal_send")
    atomic_write_json(conn_path, {
        "updated_at": now_iso,
        "total_linked_wallets": len(connections),
        "subaccounts": total_subs,
        "internal_send_alts": total_sends,
        "connections": connections,
    })
    atomic_write_json(cursor_path, {"offset": next_cursor, "pool_size": len(named_kols), "updated_at": now_iso})
    print(f"[connections] OK: scanned {len(batch)} named KOLs (cursor {cursor}->{next_cursor}/{len(named_kols)}) | +{new_subs} subs, +{new_sends} linked alts | total={len(connections)} ({total_subs} subs, {total_sends} alts)")

if __name__ == "__main__":
    main()