import { useState } from "react";
import { X } from "lucide-react";

const STEPS = [
  {
    title: "1. Sharp vs Losing KOL Divergence",
    body: "Start with the coin strip. Instead of lumping every trader into one noisy bar, perpKOLscan splits historically profitable Sharp KOLs from underwater KOLs and stamps a plain action verdict.",
  },
  {
    title: "2. Entry-Price & Chasing Check",
    body: "Check the size-weighted average entry price of profitable KOLs against current mark price so you know whether you are getting a better fill or chasing a move that already ran.",
  },
  {
    title: "3. Liquidation & Pain Clusters",
    body: "Switch to Liquidation Clusters to see exact 3% price bands where tracked KOL longs get flushed below mark and shorts get squeezed overhead.",
  },
  {
    title: "4. Follow vs Fade Screener",
    body: "Search any X handle, display name, wallet address, or coin ticker to inspect real Hyperliquid positions, leverage, liquidation prices, and PnL receipts.",
  },
];

interface Props {
  open: boolean;
  onClose: () => void;
}

export function TourModal({ open, onClose }: Props) {
  const [step, setStep] = useState(0);
  if (!open) return null;
  const cur = STEPS[step];

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Quick orientation tour"
      className="fixed inset-0 z-50 bg-[#141413]/55 flex items-center justify-center p-4"
    >
      <div className="riso-card max-w-md w-full p-5 sm:p-6 space-y-4">
        <div className="flex items-start justify-between gap-3">
          <span className="font-mono-num text-[11px] font-bold px-2 py-0.5 bg-[#ebe4d4] border border-[#141413]">
            TOUR {step + 1} / {STEPS.length}
          </span>
          <button
            onClick={onClose}
            aria-label="Skip tour"
            className="p-1 hover:bg-[#ebe4d4] border border-transparent hover:border-[#141413] cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <h4 className="font-serif-display text-3xl leading-tight">{cur.title}</h4>
        <p className="text-sm text-[#3b3831] leading-relaxed">{cur.body}</p>

        <div className="flex items-center justify-between pt-2">
          <button
            onClick={onClose}
            className="text-xs font-mono-num underline text-[#59554b] hover:text-[#141413] cursor-pointer"
          >
            Skip tour
          </button>
          <div className="flex gap-2">
            {step > 0 && (
              <button
                onClick={() => setStep(step - 1)}
                className="riso-btn px-3 py-1.5 text-xs font-bold bg-[#faf7f0] cursor-pointer"
              >
                Back
              </button>
            )}
            {step < STEPS.length - 1 ? (
              <button
                onClick={() => setStep(step + 1)}
                className="riso-btn px-4 py-1.5 text-xs font-bold bg-[#141413] text-[#faf7f0] cursor-pointer"
              >
                Next
              </button>
            ) : (
              <button
                onClick={onClose}
                className="riso-btn px-4 py-1.5 text-xs font-bold bg-[#0d8259] text-white cursor-pointer"
              >
                Start Trading
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
