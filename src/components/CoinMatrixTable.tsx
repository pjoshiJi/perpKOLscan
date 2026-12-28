import type { CoinAnalytics } from "../types";
import { fmtPrice, fmtUsd } from "../utils/format";

interface Props {
  coins: CoinAnalytics[];
  selectedCoin: string;
  onSelectCoin: (coin: string) => void;
}

export function CoinMatrixTable({ coins, selectedCoin, onSelectCoin }: Props) {
  return (
    <section aria-label="All Coins Divergence Matrix" className="riso-card overflow-hidden">
      <div className="px-5 py-4 border-b border-[#141413] bg-[#ebe4d4]/60 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="font-serif-display text-2xl sm:text-3xl leading-tight">
            All-Coins Divergence &amp; Entry Matrix
          </h3>
          <p className="text-xs text-[#59554b]">
            Click any row to inspect its Sharp vs Losing divergence meter and liquidation clusters.
          </p>
        </div>
        <span className="font-mono-num text-xs font-semibold px-2.5 py-1 bg-[#faf7f0] border border-[#141413]">
          {coins.length} ACTIVE PERPS
        </span>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse text-xs sm:text-sm">
          <thead>
            <tr className="border-b-2 border-[#141413] bg-[#f4efe4] font-mono-num text-[11px] uppercase tracking-wider text-[#59554b]">
              <th className="py-2.5 px-4">Coin</th>
              <th className="py-2.5 px-3">Mark</th>
              <th className="py-2.5 px-3">Verdict</th>
              <th className="py-2.5 px-3">Sharp %L</th>
              <th className="py-2.5 px-3">Fade %L</th>
              <th className="py-2.5 px-3">Sharp Avg Entry</th>
              <th className="py-2.5 px-3">Entry Check</th>
              <th className="py-2.5 px-4 text-right">Open USD</th>
            </tr>
          </thead>
          <tbody>
            {coins.map((c) => {
              const isSel = c.coin === selectedCoin;
              const vBadge =
                c.verdict === "SMART KOLs ALIGNED"
                  ? "bg-[#ddf2e9] text-[#0d8259] border-[#0d8259]"
                  : c.verdict === "FADE CROWDED KOLs"
                  ? "bg-[#fce4e1] text-[#df3b2a] border-[#df3b2a]"
                  : "bg-[#fbf0db] text-[#9a5c0a] border-[#c77a14]";
              const cBadge =
                c.sharp.chase_status === "BETTER ENTRY NOW"
                  ? "text-[#0d8259] font-semibold"
                  : c.sharp.chase_status === "CHASING — RAN"
                  ? "text-[#df3b2a] font-semibold"
                  : "text-[#1c4ed8]";

              return (
                <tr
                  key={c.coin}
                  onClick={() => onSelectCoin(c.coin)}
                  className={`border-b border-[#141413]/15 cursor-pointer transition-colors ${
                    isSel ? "bg-[#e1ebfc]/55" : "hover:bg-[#ebe4d4]/45"
                  }`}
                >
                  <td className="py-2.5 px-4 font-bold">
                    <span className="inline-flex items-center gap-1.5">
                      {isSel && <span className="w-1.5 h-4 bg-[#141413] inline-block" />}
                      {c.coin}
                    </span>
                  </td>
                  <td className="py-2.5 px-3 font-mono-num">{fmtPrice(c.mark_px)}</td>
                  <td className="py-2.5 px-3">
                    <span className={`inline-block px-2 py-0.5 border text-[11px] font-bold uppercase whitespace-nowrap ${vBadge}`}>
                      {c.action_side !== "WAIT" ? `${c.action_side} • ` : ""}
                      {c.verdict.replace(" — WAIT", "")}
                    </span>
                  </td>
                  <td className="py-2.5 px-3 font-mono-num font-semibold text-[#0d8259]">
                    {c.sharp.long_pct}%
                  </td>
                  <td className="py-2.5 px-3 font-mono-num font-semibold text-[#df3b2a]">
                    {c.fade.long_pct}%
                  </td>
                  <td className="py-2.5 px-3 font-mono-num">{fmtPrice(c.sharp.avg_entry_px)}</td>
                  <td className={`py-2.5 px-3 font-mono-num text-xs whitespace-nowrap ${cBadge}`}>
                    {c.sharp.chase_status}
                    {c.sharp.chase_pct !== null ? ` (${c.sharp.chase_pct > 0 ? "+" : ""}${c.sharp.chase_pct}%)` : ""}
                  </td>
                  <td className="py-2.5 px-4 font-mono-num font-semibold text-right">
                    {fmtUsd(c.total_usd)}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
