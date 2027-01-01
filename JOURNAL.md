# perpKOLscan — Build & Research Journal

## 2026-12-28 — Stage 0 to Stage 6 End-to-End Build

### Core Question
> *When crypto KOLs and SocialFi traders are heavily positioned on Hyperliquid perps, are the profitable ones aligned with the crowd — or should you fade the losing KOLs, and are you already chasing their entry?*

### Stage 0 — Edge & Data Proof
- **Universe synced:** 39,882 unique public EVM wallets across SocialFi perps platforms (`FOMO perps`, `pump.fun perps`, `Hyperliquid leaderboard`, `GMGN`, `KOLScan`).
- **Cohort split:** 19,243 historically profitable (`sharp`) vs 14,521 historically losing (`fade`), 6,118 unclassified, and 5 market makers/high-frequency bots screened out (`fills_per_active_day > 1500` or known MM blocklist).
- **Live Hyperliquid rescan (2026-12-28 05:38 UTC / 11:08 IST):**
  - Scanned 2,500 prioritized named KOLs and active SocialFi wallets in 258.5s.
  - Found **426 active traders** with real open perp positions (**280 sharp**, **146 fade**) totaling **$20,313,489.53** in live notional across **24 coins**.
  - Real-world divergence examples observed in the first live snapshot:
    - **ETH:** Sharp KOLs 94.2% long ($948.6K) vs Losing KOLs 11.0% long (89% short, $567.8K) -> `FADE CROWDED KOLs (LONG)` (+83.2 pts spread), mark price within -0.73% of Sharp weighted avg entry ($1,564.0).
    - **PUMP:** Sharp KOLs 35.9% long vs Losing KOLs 92.6% long -> `FADE CROWDED KOLs (SHORT)` (-56.7 pts spread).
    - **SOL:** Sharp KOLs 90.5% long vs Losing KOLs 19.5% long -> `FADE CROWDED KOLs (LONG)` (+71.0 pts spread).
    - **HYPE:** Sharp KOLs 93.5% long, but mark ($68.25) already ran +5.01% above Sharp avg entry ($64.99) -> flagged `CHASING — RAN`.
    - **BTC:** Sharp 45.5% long vs Fade 43.6% long -> honestly stamped `NO EDGE — WAIT`.

### Design & Product Pivot (Dead Ends Cut Early)
- **Cut:** Collectible foil trading cards and pack-ripping gimmicks. Perp traders need immediate execution clarity — divergence, entry cost basis, liquidation pain zones, and wallet receipts — not novelty cards.
- **Kept & Built:** Tactile risograph/halftone print design system (archival cream paper `#F4EFE4`, crisp `1.5px` ink borders, hard offset print shadows, editorial serif + tabular mono, zero dark-mode glow) paired with pure trader utility.

### Stage 1 & 2 — UX, Production Hardening & Browser Audit
- Built with React 19 + TypeScript strict + Vite 6 + Tailwind CSS v4 + Framer Motion (`prefers-reduced-motion` respected).
- Added inline SVG favicon, stale-data banner (>36h guard), skippable 4-step first-visit orientation tour, `robots.txt`, `llms.txt`, and JSON-LD schema.
- Audited in headless Chrome across Desktop (`1440x900`) and Mobile (`390x844`): verified **0 console errors**, **0 page errors**, working tab navigation, live ETH search filtering, and expandable position receipts.

### Stage 6 — Always-On Daily VPS Automation
- Installed and enabled `perpkolscan-daily.timer` and `perpkolscan-daily.service` on the VPS (`04:15 UTC` daily, `Persistent=true`, single-instance `flock`).
- Pipeline automatically syncs new SocialFi/KOL wallets daily, rescans live Hyperliquid positions, computes 24h position deltas/bias flips against `state/prev_positions.json`, and protects snapshots with an atomic last-good guard.
## 2027-01-01 — Continuous GitHub Actions refreshes

- GitHub's scheduled runs were delayed, leaving the site with old data. Replaced the single scheduled refresh with a chained workflow that refreshes every 10 minutes and starts a successor after about five hours.
- Each successful change is committed once and deploys Pages. Failed refreshes keep the last good data. A separate cron workflow restarts the chain if it stops.

## 2027-01-01 — Recovery from stalled refreshes

- The first run handed over normally at 04:46 IST. The second run stopped publishing after 08:16 IST while its refresh step still showed as running. The previous watchdog ignored any run that was still active.
- Added time limits around complete cycles and a continuous monitor that runs the watchdog every 10 minutes. The watchdog cancels stale runs before starting a replacement, and the shared concurrency group still prevents overlapping refreshes.
- Later logs showed that fetching Hyperliquid prices failed at 08:25, 08:35 and 08:45 IST. The loop was still retrying and kept the last good data. Added fallback prices from Hyperliquid market metadata.
