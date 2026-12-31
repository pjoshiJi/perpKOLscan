import { useCallback, useEffect, useState } from "react";
import { AlertCircle, Flame, HelpCircle, Layers, RefreshCw, Users } from "lucide-react";
import type { HealthStatus, KolSnapshot } from "./types";
import { formatUtcAndIst, fmtUsd, isStale } from "./utils/format";
import { DivergenceHero } from "./components/DivergenceHero";
import { CoinMatrixTable } from "./components/CoinMatrixTable";
import { LiquidationLadder } from "./components/LiquidationLadder";
import { FreshMovesFeed } from "./components/FreshMovesFeed";
import { FollowFadeScreener } from "./components/FollowFadeScreener";
import { TourModal } from "./components/TourModal";

type SectionTab = "divergence" | "liquidations" | "moves" | "screener";

const TOUR_KEY = "perpkolscan_tour_dismissed_v1";

export default function App() {
  const [data, setData] = useState<KolSnapshot | null>(null);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedCoinName, setSelectedCoinName] = useState<string>("BTC");
  const [activeTab, setActiveTab] = useState<SectionTab>("divergence");
  const [tourOpen, setTourOpen] = useState(false);

  const loadSnapshot = useCallback(async (isInitial = false) => {
    setRefreshing(true);
    const bust = Date.now();
    try {
      const [snapRes, healthRes] = await Promise.all([
        fetch(`${import.meta.env.BASE_URL}data/kol_snapshot.json?t=${bust}`, { cache: "no-store" }),
        fetch(`${import.meta.env.BASE_URL}data/health.json?t=${bust}`, { cache: "no-store" }).catch(() => null),
      ]);
      if (!snapRes.ok) throw new Error(`HTTP ${snapRes.status}`);
      const json: KolSnapshot = await snapRes.json();
      setData(json);
      setError(null);
      if (isInitial && json.coins?.length) {
        const hasBtc = json.coins.find((c) => c.coin === "BTC");
        setSelectedCoinName(hasBtc ? "BTC" : json.coins[0].coin);
      }
      if (healthRes && healthRes.ok) {
        const hJson: HealthStatus = await healthRes.json();
        setHealth(hJson);
      }
    } catch (e) {
      if (isInitial) setError(String(e));
    } finally {
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    loadSnapshot(true);
    const timer = window.setInterval(() => loadSnapshot(false), 5 * 60 * 1000);
    return () => window.clearInterval(timer);
  }, [loadSnapshot]);

  const closeTour = () => {
    setTourOpen(false);
    try {
      localStorage.setItem(TOUR_KEY, "1");
    } catch {
      // ignore storage restrictions
    }
  };

  if (error) {
    return (
      <main className="min-h-screen flex items-center justify-center p-6">
        <div className="riso-card max-w-md w-full p-6 space-y-3">
          <h1 className="font-serif-display text-3xl">perpKOLscan</h1>
          <p className="text-sm text-[#df3b2a] font-mono-num">
            Unable to load KOL snapshot ({error}). Run the pipeline to generate data/kol_snapshot.json.
          </p>
        </div>
      </main>
    );
  }

  if (!data) {
    return (
      <main className="min-h-screen flex items-center justify-center p-6">
        <div className="riso-card px-6 py-4 font-mono-num text-xs">
          Loading Hyperliquid KOL snapshot...
        </div>
      </main>
    );
  }

  const selectedCoin = data.coins.find((c) => c.coin === selectedCoinName) || data.coins[0];
  const degraded = health?.status === "degraded";
  const stale = degraded || isStale(data.meta.updated_at, 1.5);

  const navItems: Array<{ id: SectionTab; label: string; Icon: typeof Layers }> = [
    { id: "divergence", label: "Divergence & Entry", Icon: Layers },
    { id: "liquidations", label: "Liquidation Clusters", Icon: Flame },
    { id: "moves", label: "Fresh Moves", Icon: RefreshCw },
    { id: "screener", label: "Follow / Fade Screener", Icon: Users },
  ];

  const jumpToCoin = (coin: string) => {
    if (data.coins.some((c) => c.coin === coin)) {
      setSelectedCoinName(coin);
      setActiveTab("divergence");
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  };

  return (
    <div className="min-h-screen flex flex-col">
      {/* Clean Masthead (Zero AI Eyebrow Pills) */}
      <header className="border-b-2 border-[#141413] bg-[#faf7f0]">
        <div className="h-2 w-full halftone-bar border-b border-[#141413]/20" />
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-baseline gap-3">
            <h1 className="font-serif-display text-4xl sm:text-5xl leading-none tracking-tight">
              perpKOLscan
            </h1>
            <span className="hidden sm:inline-block font-mono-num text-[11px] font-semibold px-2 py-0.5 bg-[#ebe4d4] border border-[#141413]">
              HYPERLIQUID
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2 sm:gap-3 font-mono-num text-xs">
            <div className="px-2.5 py-1 bg-[#f4efe4] border border-[#141413]">
              <span className="text-[#59554b]">UNIVERSE: </span>
              <strong>{data.meta.wallets_in_universe.toLocaleString()}</strong>
            </div>
            <div className="px-2.5 py-1 bg-[#f4efe4] border border-[#141413]">
              <span className="text-[#59554b]">OPEN: </span>
              <strong>{fmtUsd(data.meta.total_open_notional_usd)}</strong>
            </div>
            <div
              className={`px-2.5 py-1 border border-[#141413] font-semibold ${
                stale
                  ? "bg-[#fbf0db] text-[#9a5c0a]"
                  : "bg-[#e1ebfc] text-[#1c4ed8]"
              }`}
              title={health ? `Pipeline: ${health.status.toUpperCase()} (${health.schedule})` : "Last snapshot time in IST"}
            >
              {stale ? "STALE • " : "LIVE • "}
              {health?.last_success_ist || formatUtcAndIst(data.meta.updated_at)}
            </div>
            <button
              onClick={() => loadSnapshot(false)}
              disabled={refreshing}
              aria-label="Refresh snapshot"
              className="riso-btn p-1.5 bg-[#faf7f0] cursor-pointer disabled:opacity-50"
              title="Reload latest snapshot"
            >
              <RefreshCw className={`w-4 h-4 ${refreshing ? "animate-spin" : ""}`} />
            </button>
            <button
              onClick={() => setTourOpen(true)}
              aria-label="Open quick guide"
              className="riso-btn p-1.5 bg-[#faf7f0] cursor-pointer"
              title="How to read perpKOLscan"
            >
              <HelpCircle className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Sticky Section Nav (Mobile-friendly horizontal scroll with clear visibility) */}
        <nav aria-label="Primary sections" className="border-t border-[#141413]/20 bg-[#f4efe4]">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 flex items-center gap-2 overflow-x-auto no-scrollbar py-2">
            {navItems.map(({ id, label, Icon }) => {
              const active = activeTab === id;
              return (
                <button
                  key={id}
                  onClick={() => setActiveTab(id)}
                  className={`shrink-0 px-3.5 py-1.5 text-xs sm:text-sm font-semibold border border-[#141413] inline-flex items-center gap-1.5 cursor-pointer transition-colors ${
                    active
                      ? "bg-[#141413] text-[#faf7f0]"
                      : "bg-[#faf7f0] text-[#141413] hover:bg-[#ebe4d4]"
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  <span>{label}</span>
                </button>
              );
            })}
          </div>
        </nav>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-6xl w-full mx-auto px-4 sm:px-6 py-6 space-y-6">
        {stale && (
          <div className="p-3 bg-[#fbf0db] border-2 border-[#c77a14] text-xs font-mono-num flex items-center gap-2 text-[#9a5c0a]">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>
              {degraded
                ? `Last refresh degraded (${health?.last_error || "upstream retry pending"}). Showing last good snapshot from ${health?.last_success_ist || formatUtcAndIst(data.meta.updated_at)}.`
                : `Snapshot is older than 90 minutes (${formatUtcAndIst(data.meta.updated_at)}). Autonomous 10-minute GitHub Actions refresh is queued.`}
            </span>
          </div>
        )}

        {/* Always show the First-Screen Verdict & Divergence Hero on Divergence & Liquidations */}
        {(activeTab === "divergence" || activeTab === "liquidations") && selectedCoin && (
          <DivergenceHero
            coins={data.coins}
            selectedCoin={selectedCoin}
            onSelectCoin={setSelectedCoinName}
          />
        )}

        {activeTab === "divergence" && (
          <CoinMatrixTable
            coins={data.coins}
            selectedCoin={selectedCoinName}
            onSelectCoin={setSelectedCoinName}
          />
        )}

        {activeTab === "liquidations" && selectedCoin && (
          <LiquidationLadder coin={selectedCoin} />
        )}

        {activeTab === "moves" && (
          <FreshMovesFeed
            freshMoves={data.fresh_moves}
            hasPriorDelta={data.meta.has_prior_delta}
            topConviction={data.top_conviction_positions}
            onJumpToCoin={jumpToCoin}
          />
        )}

        {activeTab === "screener" && (
          <FollowFadeScreener sharpKols={data.sharp_kols} fadeKols={data.fade_kols} />
        )}
      </main>

      {/* Clean Footer & Disclaimer */}
      <footer className="border-t-2 border-[#141413] bg-[#faf7f0] mt-10">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-5 flex flex-wrap items-center justify-between gap-3 text-xs text-[#59554b]">
          <div className="font-mono-num">
            <strong>perpKOLscan</strong> • Open-source Hyperliquid SocialFi &amp; KOL positioning radar •{" "}
            {data.meta.active_traders_with_positions} active wallets ({data.meta.active_sharp_traders} sharp / {data.meta.active_fade_traders} fade)
          </div>
          <div>
            Informational on-chain data only. Not financial advice. Verify positions independently before trading.
          </div>
        </div>
      </footer>

      <TourModal open={tourOpen} onClose={closeTour} />
    </div>
  );
}
