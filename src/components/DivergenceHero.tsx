import { motion, useReducedMotion } from "framer-motion";
import { ArrowDownRight, ArrowUpRight, AlertTriangle, CheckCircle2, MinusCircle, Target } from "lucide-react";
import type { CoinAnalytics } from "../types";
import { fmtPrice, fmtUsd } from "../utils/format";

interface Props {
  coins: CoinAnalytics[];
  selectedCoin: CoinAnalytics;
  onSelectCoin: (coin: string) => void;
}

export function DivergenceHero({ coins, selectedCoin, onSelectCoin }: Props) {
  const reduced = useReducedMotion();
  const c = selectedCoin;

  const verdictStyle =
    c.verdict === "SMART KOLs ALIGNED"
      ? { bg: "bg-[#ddf2e9]", text: "text-[#0d8259]", border: "border-[#0d8259]", Icon: CheckCircle2 }
      : c.verdict === "FADE CROWDED KOLs"
      ? { bg: "bg-[#fce4e1]", text: "text-[#df3b2a]", border: "border-[#df3b2a]", Icon: AlertTriangle }
      : { bg: "bg-[#fbf0db]", text: "text-[#9a5c0a]", border: "border-[#c77a14]", Icon: MinusCircle };

  const chaseStyle =
    c.sharp.chase_status === "BETTER ENTRY NOW"
      ? "bg-[#ddf2e9] text-[#0d8259] border-[#0d8259]"
      : c.sharp.chase_status === "NEAR SHARP ENTRY"
      ? "bg-[#e1ebfc] text-[#1c4ed8] border-[#1c4ed8]"
      : c.sharp.chase_status === "CHASING — RAN"
      ? "bg-[#fce4e1] text-[#df3b2a] border-[#df3b2a]"
      : "bg-[#ebe4d4] text-[#59554b] border-[#59554b]";

  const VerdictIcon = verdictStyle.Icon;

  return (
    <section aria-label="Sharp vs Losing KOL Divergence Meter" className="space-y-4">
      {/* Coin Selector Strip with mobile peek indicator */}
      <div className="relative">
        <div className="flex items-center gap-2 overflow-x-auto no-scrollbar pb-1 pr-10">
          {coins.slice(0, 14).map((item) => {
            const active = item.coin === c.coin;
            const dotColor =
              item.action_side === "LONG"
                ? "bg-[#0d8259]"
                : item.action_side === "SHORT"
                ? "bg-[#df3b2a]"
                : "bg-[#c77a14]";
            return (
              <button
                key={item.coin}
                onClick={() => onSelectCoin(item.coin)}
                className={`riso-btn shrink-0 px-3 py-1.5 text-sm font-semibold flex items-center gap-2 cursor-pointer ${
                  active
                    ? "bg-[#141413] text-[#faf7f0]"
                    : "bg-[#faf7f0] text-[#141413] hover:bg-[#ebe4d4]"
                }`}
              >
                <span className={`w-2 h-2 rounded-full ${dotColor}`} />
                <span>{item.coin}</span>
                <span className={`font-mono-num text-xs ${active ? "text-[#d5cfc1]" : "text-[#59554b]"}`}>
                  {fmtUsd(item.total_usd)}
                </span>
              </button>
            );
          })}
        </div>
        <div className="pointer-events-none absolute right-0 top-0 bottom-1 w-10 bg-gradient-to-l from-[#f4efe4] to-transparent" />
      </div>

      {/* Main Verdict + Entry Check Grid */}
      <motion.div
        key={c.coin}
        initial={reduced ? false : { opacity: 0, y: 6 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.18 }}
        className="grid grid-cols-1 lg:grid-cols-12 gap-4"
      >
        {/* Left 8 cols: Divergence Meter & Plain Verdict */}
        <div className="lg:col-span-8 riso-card p-5 sm:p-6 flex flex-col justify-between gap-5">
          <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[#141413]/20 pb-4">
            <div>
              <div className="flex items-center gap-2.5 flex-wrap">
                <h2 className="font-serif-display text-4xl sm:text-5xl leading-none tracking-tight">
                  {c.coin}-PERP
                </h2>
                <span className="font-mono-num text-lg sm:text-xl font-semibold px-2.5 py-0.5 bg-[#e1ebfc] text-[#1c4ed8] border border-[#141413]">
                  {fmtPrice(c.mark_px)}
                </span>
              </div>
              <p className="mt-2 text-sm sm:text-base text-[#3b3831] max-w-xl">
                {c.verdict_reason}
              </p>
            </div>

            {/* Plain-English Verdict Stamp */}
            <div className="flex flex-col items-start sm:items-end gap-1.5">
              <div
                className={`inline-flex items-center gap-2 px-3 py-1.5 border-2 font-bold text-xs sm:text-sm tracking-wide uppercase ${verdictStyle.bg} ${verdictStyle.text} ${verdictStyle.border}`}
              >
                <VerdictIcon className="w-4 h-4 shrink-0" />
                <span>{c.verdict}</span>
              </div>
              <div className="flex items-center gap-2 font-mono-num text-xs font-semibold">
                <span className="text-[#59554b]">BIAS:</span>
                <span
                  className={`px-2 py-0.5 border border-[#141413] ${
                    c.action_side === "LONG"
                      ? "bg-[#0d8259] text-white"
                      : c.action_side === "SHORT"
                      ? "bg-[#df3b2a] text-white"
                      : "bg-[#ebe4d4] text-[#141413]"
                  }`}
                >
                  {c.action_side}
                </span>
                <span className="text-[#59554b]">
                  SPREAD: {c.divergence_pts > 0 ? "+" : ""}
                  {c.divergence_pts} pts
                </span>
              </div>
            </div>
          </div>

          {/* Dual Risograph Divergence Bars */}
          <div className="space-y-4">
            {/* Sharp KOLs Bar */}
            <div>
              <div className="flex items-baseline justify-between text-xs sm:text-sm mb-1.5">
                <div className="flex items-center gap-2 font-semibold">
                  <span className="inline-block w-2.5 h-2.5 bg-[#0d8259] border border-[#141413]" />
                  <span>PROFITABLE SHARP KOLs</span>
                  <span className="font-mono-num text-xs text-[#59554b]">
                    ({c.sharp.long_count}L / {c.sharp.short_count}S • {fmtUsd(c.sharp.total_usd)})
                  </span>
                </div>
                <span className="font-mono-num font-bold text-[#0d8259]">
                  {c.sharp.long_pct}% LONG
                </span>
              </div>
              <div className="h-7 w-full border-2 border-[#141413] bg-[#fce4e1] flex overflow-hidden relative">
                <div
                  className="h-full bg-[#0d8259] border-r border-[#141413] flex items-center pl-2 text-[11px] font-mono-num font-semibold text-white transition-all"
                  style={{ width: `${Math.max(0, Math.min(100, c.sharp.long_pct))}%` }}
                >
                  {c.sharp.long_pct >= 18 ? `${fmtUsd(c.sharp.long_usd)} L` : ""}
                </div>
                <div className="flex-1 flex items-center justify-end pr-2 text-[11px] font-mono-num font-semibold text-[#df3b2a]">
                  {100 - c.sharp.long_pct >= 18 ? `${fmtUsd(c.sharp.short_usd)} S` : ""}
                </div>
              </div>
            </div>

            {/* Losing / Crowded KOLs Bar */}
            <div>
              <div className="flex items-baseline justify-between text-xs sm:text-sm mb-1.5">
                <div className="flex items-center gap-2 font-semibold">
                  <span className="inline-block w-2.5 h-2.5 bg-[#df3b2a] border border-[#141413]" />
                  <span>UNDERWATER / LOSING KOLs</span>
                  <span className="font-mono-num text-xs text-[#59554b]">
                    ({c.fade.long_count}L / {c.fade.short_count}S • {fmtUsd(c.fade.total_usd)})
                  </span>
                </div>
                <span className="font-mono-num font-bold text-[#df3b2a]">
                  {c.fade.long_pct}% LONG
                </span>
              </div>
              <div className="h-7 w-full border-2 border-[#141413] bg-[#fce4e1] flex overflow-hidden relative">
                <div
                  className="h-full bg-[#141413]/85 border-r border-[#141413] flex items-center pl-2 text-[11px] font-mono-num font-semibold text-[#faf7f0] transition-all"
                  style={{ width: `${Math.max(0, Math.min(100, c.fade.long_pct))}%` }}
                >
                  {c.fade.long_pct >= 18 ? `${fmtUsd(c.fade.long_usd)} L` : ""}
                </div>
                <div className="flex-1 flex items-center justify-end pr-2 text-[11px] font-mono-num font-semibold text-[#df3b2a]">
                  {100 - c.fade.long_pct >= 18 ? `${fmtUsd(c.fade.short_usd)} S` : ""}
                </div>
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[#141413]/15 text-xs text-[#59554b] font-mono-num">
            <span>ACTIVE TRACKED: {c.total_traders} WALLETS</span>
            <span>TOTAL OPEN NOTIONAL: {fmtUsd(c.total_usd)}</span>
          </div>
        </div>

        {/* Right 4 cols: Entry-Price & Chasing Check */}
        <div className="lg:col-span-4 riso-card p-5 sm:p-6 flex flex-col justify-between gap-4 bg-[#faf7f0]">
          <div>
            <div className="flex items-center justify-between gap-2 mb-3">
              <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[#59554b]">
                <Target className="w-4 h-4 text-[#141413]" />
                <span>Entry &amp; Chasing Check</span>
              </div>
              <span className="font-mono-num text-[11px] px-1.5 py-0.5 bg-[#ebe4d4] border border-[#141413]">
                SHARP {c.sharp.dominant_side}s
              </span>
            </div>

            <div className={`inline-block px-3 py-1 border-2 font-bold text-xs tracking-wide uppercase ${chaseStyle}`}>
              {c.sharp.chase_status}
            </div>

            <div className="mt-4 space-y-3">
              <div className="flex items-baseline justify-between border-b border-dashed border-[#141413]/25 pb-2">
                <span className="text-xs font-medium text-[#59554b]">Sharp Weighted Avg Entry</span>
                <span className="font-mono-num text-lg font-bold">{fmtPrice(c.sharp.avg_entry_px)}</span>
              </div>
              <div className="flex items-baseline justify-between border-b border-dashed border-[#141413]/25 pb-2">
                <span className="text-xs font-medium text-[#59554b]">Current Mark Price</span>
                <span className="font-mono-num text-lg font-bold text-[#1c4ed8]">{fmtPrice(c.mark_px)}</span>
              </div>
              <div className="flex items-baseline justify-between">
                <span className="text-xs font-medium text-[#59554b]">Move Since Sharp Entry</span>
                <span
                  className={`font-mono-num text-base font-bold inline-flex items-center gap-1 ${
                    c.sharp.chase_pct === null
                      ? "text-[#59554b]"
                      : c.sharp.chase_pct <= 0
                      ? "text-[#0d8259]"
                      : c.sharp.chase_pct > 2.5
                      ? "text-[#df3b2a]"
                      : "text-[#1c4ed8]"
                  }`}
                >
                  {c.sharp.chase_pct !== null ? (
                    <>
                      {c.sharp.chase_pct > 0 ? (
                        <ArrowUpRight className="w-4 h-4" />
                      ) : (
                        <ArrowDownRight className="w-4 h-4" />
                      )}
                      {c.sharp.chase_pct > 0 ? "+" : ""}
                      {c.sharp.chase_pct}%
                    </>
                  ) : (
                    "—"
                  )}
                </span>
              </div>
            </div>
          </div>

          <div className="p-3 bg-[#f4efe4] border border-[#141413]/30 text-xs text-[#3b3831] leading-relaxed">
            {c.sharp.chase_status === "BETTER ENTRY NOW" && (
              <>Price is currently <strong>more favorable</strong> than the size-weighted average entry of profitable {c.coin} KOLs.</>
            )}
            {c.sharp.chase_status === "NEAR SHARP ENTRY" && (
              <>Current mark is within <strong>2.5%</strong> of profitable KOL entries — minimal slippage vs smart money cost basis.</>
            )}
            {c.sharp.chase_status === "CHASING — RAN" && (
              <>Move already ran <strong>+{c.sharp.chase_pct}%</strong> in favor of Sharp {c.sharp.dominant_side}s. Entering here means chasing their profit cushion.</>
            )}
            {c.sharp.chase_status === "NO SHARP DATA" && (
              <>Not enough active profitable KOL entries on {c.coin} to compute a reliable cost basis.</>
            )}
          </div>
        </div>
      </motion.div>
    </section>
  );
}
