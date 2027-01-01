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
*Latest verified rescan: `2027-01-01 23:05 UTC` (`2027-01-02 04:35 AM IST`)*

| Metric | Value |
| :--- | ---: |
| **Active SocialFi & KOL Wallets** | **76,224** (`+5,564` new in 24h) |
| **Auto-Pruned / Archived** | **28,168** inactive (>20d, auto-restored if active) · **27** MM/bots screened |
| **Discovery Connections** | **16** verified Hyperliquid builder apps · **102** Day-0 WS tagged · **984** KOL subs / **1,144** linked alts |
| **Identity Profile** | **2,561** named perps traders · **255** X handles |
| **Trader Cohort Profile** | **9,118** Sharp · **10,817** Fade · **56,289** Fresh |
| **Active Wallets with Open Perps** | **1,486** live traders (734 Sharp / 752 Fade) |
| **Live Open Notional Tracked** | **$1559.77M** ($1149.93M Sharp · $409.84M Fade) across **24** coins |

**Platform Profiles:** **Hyperliquid Leaderboard:** 20,746 · **Phantom Perps:** 12,526 · **Invo:** 9,453 · **Pumpfun perps:** 7,910 · **FOMO perps:** 7,568 · **Trust Wallet:** 4,381 · **MetaMask Perps:** 4,014 · **Liquid Perps:** 2,228 · **Legend Trade:** 1,721 · **Rabby Perps:** 1,709

### Top Live Divergence Verdicts
| Coin | Mark | Verdict | Sharp %L | Fade %L | Entry Check | Open USD |
| :--- | ---: | :--- | ---: | ---: | :--- | ---: |
| **BTC** | `$4.749e+04` | **SMART KOLs ALIGNED** (`LONG`) | 68.3% L | 66.2% L | `BETTER ENTRY NOW` | $520.83M |
| **HYPE** | `$70.89` | **SMART KOLs ALIGNED** (`LONG`) | 70.1% L | 44.6% L | `CHASING — RAN` | $343.38M |
| **ETH** | `$1,559` | **NO EDGE — WAIT** (`WAIT`) | 42.7% L | 51.8% L | `CHASING — RAN` | $305.61M |
| **SOL** | `$58.88` | **FADE CROWDED KOLs** (`SHORT`) | 18.4% L | 92.9% L | `CHASING — RAN` | $85.68M |
| **PUMP** | `$0.003532` | **SMART KOLs ALIGNED** (`LONG`) | 86.3% L | 67.9% L | `CHASING — RAN` | $18.60M |
| **AAVE** | `$92.46` | **FADE CROWDED KOLs** (`SHORT`) | 27.9% L | 86.6% L | `NEAR SHARP ENTRY` | $13.34M |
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