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
*Latest verified rescan: `2027-01-01 04:55 UTC` (`2027-01-01 10:25 AM IST`)*

| Metric | Value |
| :--- | ---: |
| **Active SocialFi & KOL Wallets** | **70,705** (`+863` new in 24h) |
| **Auto-Pruned / Archived** | **28,232** inactive (>20d, auto-restored if active) · **18** MM/bots screened |
| **Discovery Connections** | **16** verified Hyperliquid builder apps · **32** Day-0 WS tagged · **500** KOL subs / **452** linked alts |
| **Identity Profile** | **1,549** named perps traders · **203** X handles |
| **Trader Cohort Profile** | **8,788** Sharp · **10,485** Fade · **51,432** Fresh |
| **Active Wallets with Open Perps** | **1,351** live traders (724 Sharp / 627 Fade) |
| **Live Open Notional Tracked** | **$2162.94M** ($1600.41M Sharp · $562.53M Fade) across **24** coins |

**Platform Profiles:** **Hyperliquid Leaderboard:** 19,700 · **Phantom Perps:** 11,517 · **Invo:** 8,836 · **Pumpfun perps:** 7,145 · **FOMO perps:** 6,923 · **Trust Wallet:** 4,011 · **MetaMask Perps:** 3,637 · **Liquid Perps:** 2,086 · **Legend Trade:** 1,654 · **Rabby Perps:** 1,560

### Top Live Divergence Verdicts
| Coin | Mark | Verdict | Sharp %L | Fade %L | Entry Check | Open USD |
| :--- | ---: | :--- | ---: | ---: | :--- | ---: |
| **BTC** | `$4.914e+04` | **FADE CROWDED KOLs** (`SHORT`) | 43.4% L | 71.3% L | `CHASING — RAN` | $829.30M |
| **HYPE** | `$70.24` | **NO EDGE — WAIT** (`WAIT`) | 61.7% L | 53.5% L | `CHASING — RAN` | $424.30M |
| **ETH** | `$1,589` | **SMART KOLs ALIGNED** (`SHORT`) | 29.1% L | 63.9% L | `CHASING — RAN` | $362.39M |
| **SOL** | `$59.91` | **FADE CROWDED KOLs** (`SHORT`) | 13.0% L | 86.5% L | `CHASING — RAN` | $115.98M |
| **PUMP** | `$0.003617` | **NO EDGE — WAIT** (`WAIT`) | 52.4% L | 49.2% L | `CHASING — RAN` | $27.68M |
| **XRP** | `$0.7397` | **FADE CROWDED KOLs** (`SHORT`) | 37.8% L | 94.3% L | `CHASING — RAN` | $25.41M |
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

GitHub Actions refreshes the wallets and meter every 10 minutes, commits the data to `main`, and redeploys GitHub Pages. One workflow run keeps doing this for about five hours, then starts its next run. A separate watchdog checks the age of the committed data, even when a refresh job still shows as running. If the data is more than 25 minutes old, it cancels the stuck run and starts a fresh one. Each refresh cycle has its own time limit. If a refresh fails, the last good data stays published.

To stop automatic updates, disable both **Autonomous 10-Minute KOL Pipeline & Pages Deploy** and **perpKOLscan refresh watchdog** in the repository's Actions tab, then cancel any active refresh or continuous monitor run. To start again, enable both workflows and run the autonomous pipeline manually on `main`.

The standalone Python pipeline in `pipeline/` can also run on Linux via two `systemd` timers (`flock`-guarded):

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