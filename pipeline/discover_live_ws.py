#!/usr/bin/env python3
"""
perpKOLscan — Day-0 Live New-Wallet Capture (WebSocket + maxBuilderFee)
Eliminates the 2-3 day Hyperliquid S3 builder_fills archive lag:
  1. Connects for a short burst (~18s) to wss://api.hyperliquid.xyz/ws (0 REST weight)
     and subscribes to live trades across major coins (BTC, ETH, SOL, HYPE, PUMP, XRP, DOGE, ZEC).
  2. Extracts buyer/seller addresses not yet in our roster.
  3. Queries maxBuilderFee against top verified SocialFi/mobile builder codes
     (Phantom Perps, FOMO perps, Pumpfun perps, Legend Trade, Axiom Perps, BasedApp, MetaMask, Trust Wallet)
     to tag brand-new SocialFi wallets on Day 0!
Zero external dependencies: uses pure Python stdlib ssl/socket WebSocket framing.
"""
import argparse, base64, concurrent.futures, json, os, re, socket, ssl, struct, sys, time, urllib.error, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE_DIR = ROOT / "pipeline" / "state"
DEFAULT_SOURCES = ROOT / "pipeline" / "sources.json"
HL_INFO_URL = "https://api.hyperliquid.xyz/info"
EVM_RE = re.compile(r"^0x[a-fA-F0-9]{40}$")
WS_COINS = ["BTC", "ETH", "SOL", "HYPE", "PUMP", "XRP", "DOGE", "ZEC"]

def atomic_write_json(path: Path, payload: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    os.replace(tmp, path)

def ws_send_text(sock, text: str):
    data = text.encode("utf-8")
    mask = os.urandom(4)
    n = len(data)
    header = bytearray([0x81])
    if n < 126:
        header.append(0x80 | n)
    elif n < 65536:
        header.append(0x80 | 126)
        header.extend(struct.pack("!H", n))
    else:
        header.append(0x80 | 127)
        header.extend(struct.pack("!Q", n))
    header.extend(mask)
    masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
    sock.sendall(bytes(header) + masked)

def recv_exact(sock, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk: raise EOFError("ws closed")
        buf.extend(chunk)
    return bytes(buf)

def ws_recv_frame(sock):
    b1, b2 = recv_exact(sock, 2)
    opcode = b1 & 0x0F
    masked = (b2 & 0x80) != 0
    length = b2 & 0x7F
    if length == 126:
        length = struct.unpack("!H", recv_exact(sock, 2))[0]
    elif length == 127:
        length = struct.unpack("!Q", recv_exact(sock, 8))[0]
    mask = recv_exact(sock, 4) if masked else b""
    payload = recv_exact(sock, length) if length else b""
    if masked:
        payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
    return opcode, payload

def sample_live_ws_traders(duration_sec: int = 18) -> tuple[set, int]:
    """Connect to wss://api.hyperliquid.xyz/ws and collect live trade buyer/seller addresses."""
    ctx = ssl.create_default_context()
    raw_sock = socket.create_connection(("api.hyperliquid.xyz", 443), timeout=10)
    sock = ctx.wrap_socket(raw_sock, server_hostname="api.hyperliquid.xyz")
    key = base64.b64encode(os.urandom(16)).decode()
    handshake = (
        "GET /ws HTTP/1.1\r\n"
        "Host: api.hyperliquid.xyz\r\n"
        "Upgrade: websocket\r\n"
        "Connection: Upgrade\r\n"
        f"Sec-WebSocket-Key: {key}\r\n"
        "Sec-WebSocket-Version: 13\r\n\r\n"
    )
    sock.sendall(handshake.encode())
    resp = b""
    while b"\r\n\r\n" not in resp:
        chunk = sock.recv(1024)
        if not chunk:
            sock.close()
            raise EOFError("WebSocket closed during handshake")
        resp += chunk
    if b"101" not in resp.splitlines()[0]:
        sock.close()
        return set(), 0

    for coin in WS_COINS:
        ws_send_text(sock, json.dumps({"method": "subscribe", "subscription": {"type": "trades", "coin": coin}}))

    seen = set()
    trade_events = 0
    deadline = time.time() + duration_sec
    sock.settimeout(2.0)
    try:
        while time.time() < deadline:
            try:
                opcode, payload = ws_recv_frame(sock)
            except socket.timeout:
                continue
            except Exception:
                break
            if opcode == 0x8: break
            if opcode == 0x9:
                # Pong
                sock.sendall(bytes([0x8A, 0x80]) + os.urandom(4))
                continue
            if opcode == 0x1:
                try:
                    msg = json.loads(payload.decode("utf-8", errors="replace"))
                except Exception:
                    continue
                if msg.get("channel") == "trades" and isinstance(msg.get("data"), list):
                    for tr in msg["data"]:
                        trade_events += 1
                        for u in tr.get("users") or []:
                            u = (u or "").strip().lower()
                            if EVM_RE.match(u): seen.add(u)
    finally:
        try: sock.close()
        except Exception: pass
    return seen, trade_events

def check_max_builder_fee(user: str, builder: str) -> int:
    body = json.dumps({"type": "maxBuilderFee", "user": user, "builder": builder}).encode()
    req = urllib.request.Request(HL_INFO_URL, data=body, headers={"Content-Type": "application/json", "User-Agent": "perpKOLscan/1.2"})
    try:
        with urllib.request.urlopen(req, timeout=6) as r:
            val = json.loads(r.read().decode())
            return int(val) if isinstance(val, (int, float, str)) and str(val).isdigit() else 0
    except Exception:
        return 0

def tag_wallet_builder(addr: str, builders: list[tuple[str, str]]) -> tuple[str, str | None]:
    for b_addr, b_name in builders:
        fee = check_max_builder_fee(addr, b_addr)
        if fee > 0:
            return addr, b_name
    return addr, None

def main():
    parser = argparse.ArgumentParser(description="Day-0 live WebSocket new-wallet sampler + maxBuilderFee SocialFi tagger")
    parser.add_argument("--duration", type=int, default=18)
    parser.add_argument("--max-check", type=int, default=30)
    parser.add_argument("--workers", type=int, default=5)
    args = parser.parse_args()

    cfg = json.loads(DEFAULT_SOURCES.read_text(encoding="utf-8"))
    all_builders = cfg.get("hyperliquid_builders") or {}
    prio_addrs = cfg.get("day0_priority_builders") or list(all_builders.keys())[:8]
    priority_builders = [(a.lower(), all_builders.get(a, "Other SocialFi")) for a in prio_addrs if a in all_builders]

    first_seen_path = STATE_DIR / "first_seen.json"
    known = set(json.loads(first_seen_path.read_text(encoding="utf-8")).keys()) if first_seen_path.exists() else set()

    day0_path = STATE_DIR / "day0_wallets.json"
    day0_doc = json.loads(day0_path.read_text(encoding="utf-8")) if day0_path.exists() else {"wallets": {}}
    day0_wallets = day0_doc.get("wallets", {})

    live_addrs, trades_n = sample_live_ws_traders(args.duration)
    unseen = [a for a in live_addrs if a not in known and a not in day0_wallets]
    to_check = unseen[: max(0, args.max_check)]

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    tagged_now = 0
    by_app = {}
    if to_check:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
            for addr, app_name in ex.map(lambda a: tag_wallet_builder(a, priority_builders), to_check):
                if app_name:
                    day0_wallets[addr] = {"address": addr, "platform": app_name, "discovered_at": now_iso, "source": "day0_ws_maxBuilderFee"}
                    tagged_now += 1
                    by_app[app_name] = by_app.get(app_name, 0) + 1

    atomic_write_json(day0_path, {
        "updated_at": now_iso,
        "last_burst_trades": trades_n,
        "last_burst_unique_traders": len(live_addrs),
        "last_burst_unseen": len(unseen),
        "total_day0_tagged": len(day0_wallets),
        "wallets": day0_wallets,
    })
    print(f"[day0-ws] OK ({args.duration}s): {trades_n} live trades, {len(live_addrs)} unique traders, {len(unseen)} unseen -> checked {len(to_check)}, tagged {tagged_now} SocialFi Day-0 ({by_app}) | total_day0={len(day0_wallets)}")

if __name__ == "__main__":
    main()