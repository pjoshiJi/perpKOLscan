<p align="center">
  <img src="assets/banner.png" alt="perpKOLscan — Hyperliquid KOL Divergence, Entry-Price Chasing Check &amp; Liquidation Pain Radar" width="100%" />
</p>

<p align="center">
  <a href="https://pjoshiji.github.io/perpKOLscan/"><img src="https://img.shields.io/badge/Live%20App-pjoshiji.github.io%2FperpKOLscan-0d8259?style=flat-square" alt="Live App" /></a>
  <img src="https://img.shields.io/badge/Python-3.11+-141413?style=flat-square&logo=python&logoColor=faf7f0" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/TypeScript-5.8-1c4ed8?style=flat-square&logo=typescript&logoColor=ffffff" alt="TypeScript" />
  <img src="https://img.shields.io/badge/React-19-0d8259?style=flat-square&logo=react&logoColor=ffffff" alt="React 19" />
  <img src="https://img.shields.io/badge/Pipeline-Auto%20Discovery%20%2B%20Daily%20Rescan-df3b2a?style=flat-square" alt="Auto Discovery Pipeline" />
  <img src="https://img.shields.io/badge/License-MIT-59554b?style=flat-square" alt="MIT License" />
</p>

### Live App: [https://pjoshiji.github.io/perpKOLscan/](https://pjoshiji.github.io/perpKOLscan/)

**perpKOLscan** is an open-source Hyperliquid perpetuals positioning radar that splits **historically profitable Sharp KOLs** from **underwater/losing SocialFi KOLs** — giving perp traders a plain-English verdict, an entry-price chasing check, real liquidation pain clusters, and instant wallet receipt lookup in a tactile risograph print interface. Data snapshots, this README, and the live GitHub Pages site auto-update daily.

---

## Live Snapshot Stats

<!-- LIVE_STATS_START -->
*Latest verified rescan: `2026-12-28 05:38 UTC` (`2026-12-28 11:08 AM IST`)*

| Metric | Value |
| :--- | ---: |
| **Active SocialFi & KOL Wallets** | **85,924** (`+22,208` new in 24h) |
| **Auto-Pruned / Archived** | **94,822** inactive (>20d, auto-restored if active) · **9** MM/bots screened |
| **Discovery Connections** | **16** verified Hyperliquid builder apps · **1** Day-0 WS tagged · **156** KOL subs / **41** linked alts |
| **Identity Profile** | **15,120** named perps traders · **1,959** X handles |
| **Trader Cohort Profile** | **28,082** Sharp · **24,766** Fade · **33,076** Fresh |
| **Active Wallets with Open Perps** | **426** live traders (280 Sharp / 146 Fade) |
| **Live Open Notional Tracked** | **$20.31M** ($9.81M Sharp · $10.51M Fade) across **24** coins |

**Platform Profiles:** **FOMO perps:** 19,685 · **Hyperliquid Leaderboard:** 18,867 · **Pumpfun perps:** 18,061 · **Phantom Perps:** 7,055 · **Legend Trade:** 6,229 · **Invo:** 5,571 · **Trust Wallet:** 2,505 · **MetaMask Perps:** 2,156 · **Liquid Perps:** 1,251 · **GMGN perps:** 1,002

### Top Live Divergence Verdicts
| Coin | Mark | Verdict | Sharp %L | Fade %L | Entry Check | Open USD |
| :--- | ---: | :--- | ---: | ---: | :--- | ---: |
| **BTC** | `$4.825e+04` | **NO EDGE — WAIT** (`WAIT`) | 45.5% L | 43.6% L | `NEAR SHARP ENTRY` | $8.07M |
| **HYPE** | `$68.25` | **SMART KOLs ALIGNED** (`LONG`) | 93.5% L | 91.1% L | `CHASING — RAN` | $2.50M |
| **ETH** | `$1,553` | **FADE CROWDED KOLs** (`LONG`) | 94.2% L | 11.0% L | `NEAR SHARP ENTRY` | $1.52M |
| **PUMP** | `$0.003204` | **FADE CROWDED KOLs** (`SHORT`) | 35.9% L | 92.6% L | `NEAR SHARP ENTRY` | $1.19M |
| **SOL** | `$59.05` | **FADE CROWDED KOLs** (`LONG`) | 90.5% L | 19.5% L | `NEAR SHARP ENTRY` | $551.8K |
| **XRP** | `$0.7785` | **SMART KOLs ALIGNED** (`LONG`) | 97.3% L | 100.0% L | `BETTER ENTRY NOW` | $98.0K |
<!-- LIVE_STATS_END -->

---

## What It Solves for Perp Traders

1. **Sharp vs Losing KOL Divergence Meter:** Compares historically profitable KOLs against underwater KOLs per coin and stamps a clear verdict: `SMART KOLs ALIGNED`, `FADE CROWDED KOLs`, or `NO EDGE — WAIT`.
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

## Architecture & Auto-Updating SocialFi Discovery Pipeline

<p align="center">
  <img src="assets/architecture.png" alt="perpKOLscan Daily SocialFi Discovery and Hyperliquid Rescan Architecture" width="100%" />
</p>

The standalone Python pipeline in `pipeline/` runs unattended on Linux via two `systemd` timers (`flock`-guarded):

- **15-Minute Incremental Discovery (`perpkolscan-discover.timer`):** Continuously catches brand-new SocialFi & KOL wallets and enriches perps names/X handles from Hyperliquid Mainnet Leaderboard (`displayName`), daily builder-fill archives (`FOMO perps`, `Pumpfun perps`), public KOLScan/GitHub feeds, and local SocialFi CSVs, stamping permanent `first_seen` timestamps.
- **Automatic Profile Classification (`pipeline/sync_socialfi_roster.py`):** Assigns every wallet a **Platform Profile** (`FOMO perps`, `Pumpfun perps`, `GMGN perps`, `KOLScan`, `Hyperliquid Leaderboard`, `Other SocialFi`), **Identity Profile** (named KOL / X handle vs SocialFi trader), and **Trader Cohort** (`sharp`, `fade`, `fresh`, or `mm_bot` screened out). Brand-new `fresh` wallets are automatically re-checked in rate-limit-safe batches until they graduate to `sharp`, `fade`, or `mm_bot`.
- **Daily Full Position Rescan & Auto-Publish (`perpkolscan-daily.timer`):** Rescans live Hyperliquid positions (`allMids` + `clearinghouseState`), writes atomic JSON snapshots with a **last-good guard**, refreshes this `README.md` via `pipeline/update_readme_stats.py`, and pushes `data/` + `README.md` to `main` — automatically redeploying the live GitHub Pages app.

### JSON Artifacts
- `data/kol_snapshot.json` — Complete snapshot consumed by the static frontend
- `data/meter.json` — Lightweight per-coin divergence verdicts & entry checks for scripts/bots
- `data/meta.json` — Scan health, wallet counts, notional totals, and UTC timestamp
- `data/roster_stats.json` — Synced SocialFi universe, `new_wallets_24h`, and platform/cohort profile breakdown

---

## Quickstart

```bash
git clone https://github.com/pjoshiJi/perpKOLscan.git
cd perpKOLscan
npm install
npm run dev
```

### Enable Unattended Auto-Discovery & Daily Rescan (`systemd`)
```bash
sudo cp pipeline/systemd/perpkolscan-*.service /etc/systemd/system/
sudo cp pipeline/systemd/perpkolscan-*.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now perpkolscan-discover.timer perpkolscan-daily.timer
systemctl list-timers "perpkolscan-*"
```

---

## Disclaimer

All figures are derived from public on-chain Hyperliquid clearinghouse states and public SocialFi wallet rosters. **Informational data only — not financial advice.** Always verify positions and risk independently.

---

**Topics:** `hyperliquid` `onchain-analytics` `crypto-kol` `perpetuals` `trading-intelligence` `data-pipeline` `typescript` `python`