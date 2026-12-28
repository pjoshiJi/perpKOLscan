import { useState } from "react";
import { Activity, RefreshCw } from "lucide-react";
import type { ConvictionPosition, FreshMove } from "../types";
import { fmtPrice, fmtSignedUsd, fmtUsd, shortAddr } from "../utils/format";

interface Props {
  freshMoves: FreshMove[];
  hasPriorDelta: boolean;
  topConviction: ConvictionPosition[];
  onJumpToCoin: (coin: string) => void;
}

export function FreshMovesFeed({ freshMoves, hasPriorDelta, topConviction, onJumpToCoin }: Props) {
  const [cohortFilter, setCohortFilter] = useState<"all" | "sharp" | "fade">("all");
  const [sideFilter, setSideFilter] = useState<"all" | "LONG" | "SHORT">("all");

  const filteredConviction = topConviction.filter((p) => {
    if (cohortFilter !== "all" && p.cohort !== cohortFilter) return false;
    if (sideFilter !== "all" && p.side !== sideFilter) return false;
    return true;
  });

  return (
    <section aria-label="Fresh Moves and High Conviction Positions" className="space-y-5">
      {/* Real Snapshot-to-Snapshot Bias Flips & Fresh Opens */}
      <div className="riso-card p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#141413]/20 pb-4">
          <div>
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#59554b]">
              <RefreshCw className="w-4 h-4 text-[#1c4ed8]" />
              <span>Fresh Moves &amp; Bias Flips</span>
            </div>
            <h3 className="font-serif-display text-3xl mt-1">
              24h Position Opens, Flips &amp; Size-Ups
            </h3>
          </div>
          <span className="font-mono-num text-xs px-2.5 py-1 bg-[#ebe4d4] border border-[#141413]">
            {hasPriorDelta ? `${freshMoves.length} REAL DELTAS` : "BASELINE RECORDED"}
          </span>
        </div>

        {hasPriorDelta && freshMoves.length > 0 ? (
          <div className="mt-4 divide-y divide-[#141413]/15">
            {freshMoves.slice(0, 15).map((m, idx) => {
              const badge =
                m.type === "BIAS_FLIP"
                  ? "bg-[#fbf0db] text-[#9a5c0a] border-[#c77a14]"
                  : m.type === "NEW_OPEN"
                  ? "bg-[#ddf2e9] text-[#0d8259] border-[#0d8259]"
                  : m.type === "CLOSED"
                  ? "bg-[#ebe4d4] text-[#59554b] border-[#141413]"
                  : "bg-[#e1ebfc] text-[#1c4ed8] border-[#1c4ed8]";
              return (
                <div key={`${m.address}-${m.coin}-${idx}`} className="py-3 flex flex-wrap items-center justify-between gap-2 text-xs sm:text-sm">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className={`px-2 py-0.5 border font-mono-num text-[11px] font-bold ${badge}`}>
                      {m.type.replace("_", " ")}
                    </span>
                    <span className="font-bold">{m.display_name}</span>
                    {m.x_handle && <span className="font-mono-num text-xs text-[#1c4ed8]">{m.x_handle}</span>}
                    <span className={`font-mono-num text-[10px] px-1.5 py-0.5 border uppercase ${m.cohort === "sharp" ? "bg-[#ddf2e9] text-[#0d8259] border-[#0d8259]" : "bg-[#fce4e1] text-[#df3b2a] border-[#df3b2a]"}`}>
                      {m.cohort}
                    </span>
                  </div>
                  <div className="flex items-center gap-3 font-mono-num text-xs">
                    <button
                      onClick={() => onJumpToCoin(m.coin)}
                      className="underline font-bold hover:text-[#1c4ed8] cursor-pointer"
                    >
                      {m.coin} {m.side}
                    </button>
                    <span className="font-bold">{fmtSignedUsd(m.delta_usd)}</span>
                    <span className="text-[#59554b]">@ {fmtPrice(m.entry_px)}</span>
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
          <div className="mt-4 p-4 bg-[#f4efe4] border border-dashed border-[#141413]/40 text-xs sm:text-sm text-[#3b3831]">
            <strong>Snapshot delta baseline recorded.</strong> The daily pipeline stores each run&apos;s open positions in <code className="font-mono-num">state/prev_positions.json</code> and automatically emits real <strong>NEW OPEN</strong>, <strong>BIAS FLIP</strong>, <strong>SIZE UP</strong>, and <strong>CLOSED</strong> events on every subsequent rescan — zero fabricated history.
          </div>
        )}
      </div>

      {/* Highest-Conviction Active Positions */}
      <div className="riso-card overflow-hidden">
        <div className="px-5 py-4 border-b border-[#141413] bg-[#ebe4d4]/60 flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#59554b]">
              <Activity className="w-4 h-4 text-[#141413]" />
              <span>Highest-Conviction Active Positions</span>
            </div>
            <h3 className="font-serif-display text-2xl sm:text-3xl mt-0.5">
              Largest Live KOL Perp Bets Right Now
            </h3>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs font-mono-num">
            {(["all", "sharp", "fade"] as const).map((f) => (
              <button
                key={f}
                onClick={() => setCohortFilter(f)}
                className={`px-2.5 py-1 border border-[#141413] uppercase font-semibold cursor-pointer ${
                  cohortFilter === f ? "bg-[#141413] text-[#faf7f0]" : "bg-[#faf7f0] text-[#141413]"
                }`}
              >
                {f}
              </button>
            ))}
            <span className="text-[#59554b]">|</span>
            {(["all", "LONG", "SHORT"] as const).map((s) => (
              <button
                key={s}
                onClick={() => setSideFilter(s)}
                className={`px-2.5 py-1 border border-[#141413] uppercase font-semibold cursor-pointer ${
                  sideFilter === s ? "bg-[#141413] text-[#faf7f0]" : "bg-[#faf7f0] text-[#141413]"
                }`}
              >
                {s}
              </button>
            ))}
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs sm:text-sm">
            <thead>
              <tr className="border-b-2 border-[#141413] bg-[#f4efe4] font-mono-num text-[11px] uppercase tracking-wider text-[#59554b]">
                <th className="py-2.5 px-4">Trader</th>
                <th className="py-2.5 px-3">Cohort</th>
                <th className="py-2.5 px-3">Coin / Side</th>
                <th className="py-2.5 px-3 text-right">Size USD</th>
                <th className="py-2.5 px-3 text-right">Entry</th>
                <th className="py-2.5 px-3 text-right">Liq Price</th>
                <th className="py-2.5 px-3 text-right">Lev</th>
                <th className="py-2.5 px-4 text-right">uPnL</th>
              </tr>
            </thead>
            <tbody>
              {filteredConviction.map((p, idx) => (
                <tr key={`${p.address}-${p.coin}-${idx}`} className="border-b border-[#141413]/15 hover:bg-[#ebe4d4]/40">
                  <td className="py-2.5 px-4">
                    <div className="font-bold text-[#141413]">{p.display_name}</div>
                    <div className="font-mono-num text-[11px] text-[#59554b]">
                      {p.x_handle || shortAddr(p.address)}
                    </div>
                  </td>
                  <td className="py-2.5 px-3">
                    <span
                      className={`font-mono-num text-[10px] font-bold uppercase px-2 py-0.5 border ${
                        p.cohort === "sharp"
                          ? "bg-[#ddf2e9] text-[#0d8259] border-[#0d8259]"
                          : "bg-[#fce4e1] text-[#df3b2a] border-[#df3b2a]"
                      }`}
                    >
                      {p.cohort === "sharp" ? "SHARP" : "FADE"}
                    </span>
                  </td>
                  <td className="py-2.5 px-3 font-mono-num">
                    <button
                      onClick={() => onJumpToCoin(p.coin)}
                      className="font-bold hover:underline cursor-pointer mr-1.5"
                    >
                      {p.coin}
                    </button>
                    <span
                      className={`px-1.5 py-0.5 text-[10px] font-bold border border-[#141413] ${
                        p.side === "LONG" ? "bg-[#0d8259] text-white" : "bg-[#df3b2a] text-white"
                      }`}
                    >
                      {p.side}
                    </span>
                  </td>
                  <td className="py-2.5 px-3 font-mono-num font-bold text-right">{fmtUsd(p.size_usd)}</td>
                  <td className="py-2.5 px-3 font-mono-num text-right">{fmtPrice(p.entry_px)}</td>
                  <td className="py-2.5 px-3 font-mono-num text-right text-[#df3b2a]">{fmtPrice(p.liq_px)}</td>
                  <td className="py-2.5 px-3 font-mono-num text-right">{p.leverage}x</td>
                  <td
                    className={`py-2.5 px-4 font-mono-num font-bold text-right ${
                      p.unrealized_pnl >= 0 ? "text-[#0d8259]" : "text-[#df3b2a]"
                    }`}
                  >
                    {fmtSignedUsd(p.unrealized_pnl)}
                  </td>
                </tr>
              ))}
              {filteredConviction.length === 0 && (
                <tr>
                  <td colSpan={8} className="py-6 text-center font-mono-num text-xs text-[#59554b]">
                    No active positions match that filter.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}
