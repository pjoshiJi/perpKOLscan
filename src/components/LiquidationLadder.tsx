import { Flame } from "lucide-react";
import type { CoinAnalytics, LiqZone } from "../types";
import { fmtPrice, fmtUsd } from "../utils/format";

interface Props {
  coin: CoinAnalytics;
}

function ZoneRow({
  zone,
  maxUsd,
  kind,
}: {
  zone: LiqZone;
  maxUsd: number;
  kind: "squeeze" | "flush";
}) {
  const widthPct = maxUsd > 0 ? Math.max(8, Math.round((zone.usd_at_risk / maxUsd) * 100)) : 10;
  const barColor = kind === "squeeze" ? "bg-[#0d8259]" : "bg-[#df3b2a]";
  const tintBg = kind === "squeeze" ? "bg-[#ddf2e9]" : "bg-[#fce4e1]";
  const textCol = kind === "squeeze" ? "text-[#0d8259]" : "text-[#df3b2a]";

  return (
    <div className="grid grid-cols-12 items-center gap-2 py-2 border-b border-[#141413]/15 last:border-b-0 text-xs">
      <div className="col-span-5 sm:col-span-4 font-mono-num">
        <div className="font-semibold text-[#141413]">
          {fmtPrice(zone.price_low)} – {fmtPrice(zone.price_high)}
        </div>
        <div className={`text-[11px] font-medium ${textCol}`}>
          {kind === "squeeze" ? "+" : "-"}
          {zone.dist_pct}% from mark
        </div>
      </div>
      <div className="col-span-4 sm:col-span-5">
        <div className={`h-5 w-full border border-[#141413] ${tintBg} overflow-hidden`}>
          <div className={`h-full ${barColor}`} style={{ width: `${widthPct}%` }} />
        </div>
      </div>
      <div className="col-span-3 text-right font-mono-num">
        <div className="font-bold text-[#141413]">{fmtUsd(zone.usd_at_risk)}</div>
        <div className="text-[11px] text-[#59554b]">
          {zone.trader_count} {zone.trader_count === 1 ? "wallet" : "wallets"}
        </div>
      </div>
    </div>
  );
}

export function LiquidationLadder({ coin }: Props) {
  const { long_flush_zones, short_squeeze_zones, total_long_liq_usd, total_short_liq_usd } =
    coin.liq_clusters;

  const allUsd = [...long_flush_zones, ...short_squeeze_zones].map((z) => z.usd_at_risk);
  const maxUsd = allUsd.length ? Math.max(...allUsd) : 1;

  // Sort short squeeze zones high-to-low (furthest above mark on top)
  const squeezeOrdered = [...short_squeeze_zones].sort((a, b) => b.price_mid - a.price_mid);
  // Sort long flush zones high-to-low (closest below mark on top)
  const flushOrdered = [...long_flush_zones].sort((a, b) => b.price_mid - a.price_mid);

  return (
    <section aria-label="KOL Liquidation and Pain Clusters" className="riso-card p-5 sm:p-6 space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#141413]/20 pb-4">
        <div>
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#59554b]">
            <Flame className="w-4 h-4 text-[#df3b2a]" />
            <span>KOL Liquidation &amp; Pain Clusters</span>
          </div>
          <h3 className="font-serif-display text-3xl mt-1">
            Where {coin.coin} KOLs Get Squeezed or Flushed
          </h3>
          <p className="text-xs sm:text-sm text-[#59554b] mt-1">
            Real open-position liquidation prices from Hyperliquid clearinghouse states, grouped into 3% price bands.
          </p>
        </div>

        <div className="flex gap-2 font-mono-num text-xs">
          <div className="px-3 py-1.5 bg-[#ddf2e9] border border-[#141413]">
            <div className="text-[10px] text-[#59554b] uppercase">Short Liq Overhead</div>
            <div className="font-bold text-[#0d8259] text-sm">{fmtUsd(total_short_liq_usd)}</div>
          </div>
          <div className="px-3 py-1.5 bg-[#fce4e1] border border-[#141413]">
            <div className="text-[10px] text-[#59554b] uppercase">Long Liq Below</div>
            <div className="font-bold text-[#df3b2a] text-sm">{fmtUsd(total_long_liq_usd)}</div>
          </div>
        </div>
      </div>

      {/* Above Mark: Short Squeeze Zones */}
      <div>
        <div className="text-xs font-bold uppercase tracking-wider text-[#0d8259] mb-2">
          ▲ Short Squeeze Zones (Above Mark)
        </div>
        {squeezeOrdered.length > 0 ? (
          <div className="px-3 bg-[#f4efe4]/60 border border-[#141413]/25">
            {squeezeOrdered.map((z, i) => (
              <ZoneRow key={`sq-${i}`} zone={z} maxUsd={maxUsd} kind="squeeze" />
            ))}
          </div>
        ) : (
          <div className="p-3 text-xs font-mono-num text-[#59554b] bg-[#f4efe4]/60 border border-dashed border-[#141413]/30">
            No tracked KOL short liquidation clusters within +45% of mark price.
          </div>
        )}
      </div>

      {/* Mark Price Divider */}
      <div className="flex items-center gap-3 py-1">
        <div className="flex-1 h-[2px] bg-[#1c4ed8]" />
        <span className="font-mono-num text-xs font-bold px-3 py-1 bg-[#1c4ed8] text-white border border-[#141413]">
          MARK {fmtPrice(coin.mark_px)}
        </span>
        <div className="flex-1 h-[2px] bg-[#1c4ed8]" />
      </div>

      {/* Below Mark: Long Flush Zones */}
      <div>
        <div className="text-xs font-bold uppercase tracking-wider text-[#df3b2a] mb-2">
          ▼ Long Flush Zones (Below Mark)
        </div>
        {flushOrdered.length > 0 ? (
          <div className="px-3 bg-[#f4efe4]/60 border border-[#141413]/25">
            {flushOrdered.map((z, i) => (
              <ZoneRow key={`fl-${i}`} zone={z} maxUsd={maxUsd} kind="flush" />
            ))}
          </div>
        ) : (
          <div className="p-3 text-xs font-mono-num text-[#59554b] bg-[#f4efe4]/60 border border-dashed border-[#141413]/30">
            No tracked KOL long liquidation clusters within -45% of mark price.
          </div>
        )}
      </div>
    </section>
  );
}
