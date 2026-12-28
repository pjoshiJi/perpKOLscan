<p align="center">
  <img src="assets/banner.png" alt="perpKOLscan — Hyperliquid KOL Divergence, Entry-Price Chasing Check &amp; Liquidation Pain Radar" width="100%" />
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11+-141413?style=flat-square&logo=python&logoColor=faf7f0" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/TypeScript-5.8-1c4ed8?style=flat-square&logo=typescript&logoColor=ffffff" alt="TypeScript" />
  <img src="https://img.shields.io/badge/React-19-0d8259?style=flat-square&logo=react&logoColor=ffffff" alt="React 19" />
  <img src="https://img.shields.io/badge/Hyperliquid-Public%20API-df3b2a?style=flat-square" alt="Hyperliquid Public API" />
  <img src="https://img.shields.io/badge/Pipeline-Daily%20systemd-141413?style=flat-square" alt="Daily systemd pipeline" />
  <img src="https://img.shields.io/badge/License-MIT-59554b?style=flat-square" alt="MIT License" />
</p>

**perpKOLscan** is an open-source Hyperliquid perpetuals positioning radar that splits **historically profitable Sharp KOLs** from **underwater/losing SocialFi KOLs** — giving perp traders a plain-English verdict, an entry-price chasing check, real liquidation pain clusters, and instant wallet receipt lookup in a tactile risograph print interface.

---

## Live Snapshot Stats

*Latest verified rescan: `2026-12-28 05:38 UTC` (`11:08 AM IST`)*

| Metric | Value |
| :--- | ---: |
| **SocialFi & KOL Universe Tracked** | **39,882** wallets (3,488 named, 477 X handles) |
| **Cohort Breakdown** | **19,243** Sharp (profitable) · **14,521** Fade (losing) · **5** MM/bots screened |
| **Active Wallets with Open Perps** | **426** live traders (280 Sharp / 146 Fade) |
| **Live Open Notional Tracked** | **$20.31M** ($9.81M Sharp · $10.51M Fade) across **24 coins** |

---

## What It Solves for Perp Traders

1. **Sharp vs Losing KOL Divergence Meter:** Instead of a single noisy long/short bar, compares profitable KOLs against historically underwater KOLs per coin and stamps a clear verdict: `SMART KOLs ALIGNED`, `FADE CROWDED KOLs`, or `NO EDGE — WAIT`.
2. **Entry-Price & Chasing Check:** Computes the size-weighted average entry price of profitable KOLs vs live Hyperliquid mark price, flagging `BETTER ENTRY NOW`, `NEAR SHARP ENTRY`, or `CHASING — RAN`.
3. **KOL Liquidation & Pain Clusters:** Aggregates real `liquidationPx` levels from Hyperliquid clearinghouse states into 3% price bands to show where tracked shorts get squeezed overhead and longs get flushed below mark.
4. **Fresh Moves & Bias Flips Feed:** Records snapshot-to-snapshot `NEW OPEN`, `BIAS FLIP`, `SIZE UP`, and `CLOSED` events automatically alongside the largest live conviction bets — with zero fabricated history.
5. **Follow vs Fade Screener & Receipt Lookup:** Instant search across X handles, display names, `0x` wallet addresses, or coin tickers with expandable position receipts (entry, mark, liquidation price, distance to liq, leverage, and uPnL).

---

## Interface Previews

### Desktop — Divergence Meter, Entry Check & All-Coins Matrix
<p align="center">
  <img src="assets/desktop-divergence.png" alt="perpKOLscan Desktop Divergence Meter and Entry Check" width="100%" />
</p>

### Desktop — KOL Liquidation & Pain Clusters Ladder
<p align="center">
  <img src="assets/desktop-liquidations.png" alt="perpKOLscan Desktop Liquidation Clusters Ladder" width="100%" />
</p>

### Follow vs Fade Screener & Mobile View
<table>
  <tr>
    <td width="68%">
      <img src="assets/desktop-screener.png" alt="perpKOLscan Follow vs Fade Screener" width="100%" />
    </td>
    <td width="32%">
      <img src="assets/mobile-divergence.png" alt="perpKOLscan Mobile View" width="100%" />
    </td>
  </tr>
</table>

---

## Architecture & Daily Auto-Updating Pipeline

<p align="center">
  <img src="assets/architecture.png" alt="perpKOLscan Daily SocialFi Discovery and Hyperliquid Rescan Architecture" width="100%" />
</p>

The standalone Python pipeline in `pipeline/` runs completely unattended on a Linux server via `systemd` (`flock`-guarded, zero external runtime dependencies beyond Python 3 stdlib):

- **Stage 1 (`pipeline/sync_socialfi_roster.py`):** Discovers, merges, and deduplicates public SocialFi & KOL wallets from configured CSV/JSON sources and screens out known market makers and high-frequency bots (`fills_per_active_day > 1500`).
- **Stage 2 (`pipeline/rescan_kols.py`):** Queries public Hyperliquid Info API (`allMids` + `clearinghouseState`) with polite concurrency and retry backoff, computes per-coin divergence, entry chasing status, 3% liquidation pain bands, and snapshot-to-snapshot bias flips, and writes atomic JSON artifacts with a **last-good snapshot guard**.

### JSON Artifacts
- `data/kol_snapshot.json` — Complete snapshot consumed by the static frontend
- `data/meter.json` — Lightweight per-coin divergence verdicts & entry checks for scripts/bots
- `data/meta.json` — Scan health, wallet counts, notional totals, and UTC timestamp
- `data/roster_stats.json` — Daily synced SocialFi universe breakdown

---

## Quickstart

### 1. Run the Frontend Locally
```bash
git clone https://github.com/pjoshiJi/perpKOLscan.git
cd perpKOLscan
npm install
npm run dev
```

Build a static bundle (deployable to GitHub Pages, Cloudflare Pages, or any static host):
```bash
npm run build
```

### 2. Run the Data Pipeline Manually
```bash
# Sync SocialFi & KOL wallet roster (point SOCIALFI_SOURCES_DIR to your local CSV folder)
python3 pipeline/sync_socialfi_roster.py --sources-dir /path/to/socialfi-lists

# Rescan live Hyperliquid positions and refresh data/*.json
python3 pipeline/rescan_kols.py --limit 2500 --workers 10

# Copy fresh JSON snapshots into public/data/ for static frontend serving
cp data/*.json public/data/
```

### 3. Enable Daily Unattended Auto-Updates (`systemd`)
```bash
sudo cp pipeline/systemd/perpkolscan-daily.service /etc/systemd/system/
sudo cp pipeline/systemd/perpkolscan-daily.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now perpkolscan-daily.timer
systemctl list-timers perpkolscan-daily.timer
```

---

## Repository Structure

```text
perpKOLscan/
├── assets/          # Custom risograph banner, architecture diagram, desktop & mobile screenshots
├── data/            # Fresh Hyperliquid KOL JSON snapshots (kol_snapshot, meter, meta, roster_stats)
├── pipeline/        # Standalone Python daily SocialFi sync + Hyperliquid rescan + systemd units
├── public/          # Static assets, robots.txt, llms.txt, and served JSON snapshots
├── src/             # React 19 + TypeScript + Tailwind v4 risograph frontend
├── JOURNAL.md       # Running research & build log
└── LICENSE          # MIT
```

---

## Disclaimer

All figures are derived from public on-chain Hyperliquid clearinghouse states and public SocialFi wallet rosters. **Informational data only — not financial advice.** Always verify positions and risk independently.

---

**Topics:** `hyperliquid` `onchain-analytics` `crypto-kol` `perpetuals` `trading-intelligence` `data-pipeline` `typescript` `python`