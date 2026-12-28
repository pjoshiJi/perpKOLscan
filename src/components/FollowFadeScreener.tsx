import { useMemo, useState } from "react";
import { ChevronDown, ChevronUp, Search, ShieldCheck, TrendingDown } from "lucide-react";
import type { Trader } from "../types";
import { fmtPrice, fmtSignedUsd, fmtUsd, shortAddr } from "../utils/format";

interface Props {
  sharpKols: Trader[];
  fadeKols: Trader[];
}

export function FollowFadeScreener({ sharpKols, fadeKols }: Props) {
  const [tab, setTab] = useState<"sharp" | "fade">("sharp");
  const [query, setQuery] = useState("");
  const [expanded, setExpanded] = useState<string | null>(null);

  const list = useMemo(() => {
    const q = query.trim().toLowerCase();
    // If searching, search across BOTH cohorts so instant lookup finds anyone immediately
    const pool = q ? [...sharpKols, ...fadeKols] : tab === "sharp" ? sharpKols : fadeKols;
    if (!q) return pool;
    return pool.filter(
      (t) =>
        t.display_name.toLowerCase().includes(q) ||
        t.x_handle.toLowerCase().includes(q) ||
        t.address.toLowerCase().includes(q) ||
        t.positions.some((p) => p.coin.toLowerCase().includes(q))
    );
  }, [sharpKols, fadeKols, tab, query]);

  return (
    <section aria-label="Follow vs Fade Screener and Instant Position Lookup" className="riso-card overflow-hidden">
      <div className="p-5 sm:p-6 border-b border-[#141413] bg-[#ebe4d4]/60 space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h3 className="font-serif-display text-3xl leading-tight">
              Follow vs Fade Screener &amp; Receipt Lookup
            </h3>
            <p className="text-xs sm:text-sm text-[#59554b] mt-1">
              Search any X handle, name, wallet <code className="font-mono-num">0x...</code>, or coin ticker to inspect live open perp positions, entry prices, and liquidation levels.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => {
                setTab("sharp");
                setQuery("");
              }}
              className={`riso-btn px-3 py-1.5 text-xs font-bold uppercase inline-flex items-center gap-1.5 cursor-pointer ${
                tab === "sharp" && !query
                  ? "bg-[#0d8259] text-white"
                  : "bg-[#faf7f0] text-[#141413]"
              }`}
            >
              <ShieldCheck className="w-3.5 h-3.5" />
              Sharp to Track ({sharpKols.length})
            </button>
            <button
              onClick={() => {
                setTab("fade");
                setQuery("");
              }}
              className={`riso-btn px-3 py-1.5 text-xs font-bold uppercase inline-flex items-center gap-1.5 cursor-pointer ${
                tab === "fade" && !query
                  ? "bg-[#df3b2a] text-white"
                  : "bg-[#faf7f0] text-[#141413]"
              }`}
            >
              <TrendingDown className="w-3.5 h-3.5" />
              Underwater to Fade ({fadeKols.length})
            </button>
          </div>
        </div>

        {/* Instant Search Input */}
        <div className="relative max-w-xl">
          <Search className="w-4 h-4 text-[#59554b] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search @handle, trader name, 0x wallet, or coin (e.g. BTC, SOL, HYPE)..."
            aria-label="Search KOL handle, wallet, or coin"
            className="w-full pl-9 pr-3 py-2 text-sm bg-[#faf7f0] border-2 border-[#141413] font-mono-num placeholder:font-sans placeholder:text-[#7a7568] focus:outline-none focus:bg-white"
          />
        </div>
      </div>

      <div className="divide-y divide-[#141413]/20">
        {list.slice(0, 50).map((t) => {
          const isOpen = expanded === t.address;
          return (
            <div key={t.address} className="bg-[#faf7f0]">
              <button
                onClick={() => setExpanded(isOpen ? null : t.address)}
                className="w-full text-left px-4 sm:px-5 py-3.5 hover:bg-[#ebe4d4]/40 flex flex-wrap items-center justify-between gap-3 cursor-pointer"
              >
                <div className="flex items-center gap-3 min-w-[200px]">
                  <span
                    className={`font-mono-num text-[10px] font-bold uppercase px-2 py-0.5 border ${
                      t.cohort === "sharp"
                        ? "bg-[#ddf2e9] text-[#0d8259] border-[#0d8259]"
                        : "bg-[#fce4e1] text-[#df3b2a] border-[#df3b2a]"
                    }`}
                  >
                    {t.cohort === "sharp" ? "SHARP" : "FADE"}
                  </span>
                  <div>
                    <div className="font-bold text-sm sm:text-base flex items-center gap-2">
                      <span>{t.display_name}</span>
                      {t.x_handle && (
                        <span className="font-mono-num text-xs font-normal text-[#1c4ed8]">
                          {t.x_handle}
                        </span>
                      )}
                    </div>
                    <div className="font-mono-num text-[11px] text-[#59554b]">
                      {shortAddr(t.address)} • {t.platform} • {t.active_days}d active
                    </div>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-4 sm:gap-6 font-mono-num text-xs">
                  <div>
                    <div className="text-[10px] text-[#59554b] uppercase">Hist. Closed PnL</div>
                    <div className={`font-bold ${t.closed_pnl >= 0 ? "text-[#0d8259]" : "text-[#df3b2a]"}`}>
                      {fmtSignedUsd(t.closed_pnl)}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] text-[#59554b] uppercase">Live Notional</div>
                    <div className="font-bold">{fmtUsd(t.total_open_usd)}</div>
                  </div>
                  <div>
                    <div className="text-[10px] text-[#59554b] uppercase">Bias</div>
                    <span
                      className={`px-1.5 py-0.5 text-[10px] font-bold border border-[#141413] ${
                        t.bias === "LONG"
                          ? "bg-[#0d8259] text-white"
                          : t.bias === "SHORT"
                          ? "bg-[#df3b2a] text-white"
                          : "bg-[#ebe4d4] text-[#141413]"
                      }`}
                    >
                      {t.bias} ({t.position_count})
                    </span>
                  </div>
                  <div>
                    <div className="text-[10px] text-[#59554b] uppercase">Live uPnL</div>
                    <div className={`font-bold ${t.unrealized_pnl >= 0 ? "text-[#0d8259]" : "text-[#df3b2a]"}`}>
                      {fmtSignedUsd(t.unrealized_pnl)}
                    </div>
                  </div>
                  {isOpen ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                </div>
              </button>

              {isOpen && (
                <div className="px-4 sm:px-6 pb-4 pt-2 bg-[#f4efe4]/75 border-t border-dashed border-[#141413]/25 overflow-x-auto">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono-num text-[#59554b] mb-2">
                    <span>WALLET: {t.address}</span>
                    <span>ACCOUNT VALUE: {fmtUsd(t.account_value)} • FILLS: {t.fills.toLocaleString()}</span>
                  </div>
                  <table className="w-full text-left border-collapse font-mono-num text-xs">
                    <thead>
                      <tr className="border-b border-[#141413]/30 text-[10px] uppercase text-[#59554b]">
                        <th className="py-1.5 pr-3">Coin</th>
                        <th className="py-1.5 px-2">Side</th>
                        <th className="py-1.5 px-2 text-right">Size USD</th>
                        <th className="py-1.5 px-2 text-right">Entry</th>
                        <th className="py-1.5 px-2 text-right">Mark</th>
                        <th className="py-1.5 px-2 text-right">Liq Price</th>
                        <th className="py-1.5 px-2 text-right">To Liq</th>
                        <th className="py-1.5 px-2 text-right">Lev</th>
                        <th className="py-1.5 pl-2 text-right">uPnL (ROE)</th>
                      </tr>
                    </thead>
                    <tbody>
                      {t.positions.map((p, i) => (
                        <tr key={`${p.coin}-${i}`} className="border-b border-[#141413]/10 last:border-b-0">
                          <td className="py-1.5 pr-3 font-bold">{p.coin}</td>
                          <td className="py-1.5 px-2">
                            <span className={p.side === "LONG" ? "text-[#0d8259] font-bold" : "text-[#df3b2a] font-bold"}>
                              {p.side}
                            </span>
                          </td>
                          <td className="py-1.5 px-2 text-right font-semibold">{fmtUsd(p.size_usd)}</td>
                          <td className="py-1.5 px-2 text-right">{fmtPrice(p.entry_px)}</td>
                          <td className="py-1.5 px-2 text-right">{fmtPrice(p.mark_px)}</td>
                          <td className="py-1.5 px-2 text-right text-[#df3b2a]">{fmtPrice(p.liq_px)}</td>
                          <td className="py-1.5 px-2 text-right">
                            {p.dist_to_liq_pct !== null ? `${p.dist_to_liq_pct}%` : "—"}
                          </td>
                          <td className="py-1.5 px-2 text-right">{p.leverage}x</td>
                          <td className={`py-1.5 pl-2 text-right font-bold ${p.unrealized_pnl >= 0 ? "text-[#0d8259]" : "text-[#df3b2a]"}`}>
                            {fmtSignedUsd(p.unrealized_pnl)} ({p.roe_pct > 0 ? "+" : ""}{p.roe_pct}%)
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          );
        })}
        {list.length === 0 && (
          <div className="p-8 text-center font-mono-num text-xs text-[#59554b]">
            No matching KOL wallets found for &ldquo;{query}&rdquo;.
          </div>
        )}
      </div>
    </section>
  );
}
