export interface Position {
  coin: string;
  side: "LONG" | "SHORT";
  size_usd: number;
  entry_px: number;
  mark_px: number;
  liq_px: number | null;
  dist_to_liq_pct: number | null;
  leverage: number;
  unrealized_pnl: number;
  roe_pct: number;
}

export interface Trader {
  address: string;
  display_name: string;
  x_handle: string;
  platform: string;
  cohort: "sharp" | "fade";
  closed_pnl: number;
  fills: number;
  active_days: number;
  account_value: number;
  total_open_usd: number;
  net_signed_usd: number;
  bias: "LONG" | "SHORT" | "HEDGED";
  unrealized_pnl: number;
  position_count: number;
  positions: Position[];
}

export interface LiqZone {
  price_low: number;
  price_high: number;
  price_mid: number;
  dist_pct: number;
  usd_at_risk: number;
  trader_count: number;
  sharp_usd: number;
  fade_usd: number;
}

export interface CoinAnalytics {
  coin: string;
  mark_px: number;
  verdict: "SMART KOLs ALIGNED" | "FADE CROWDED KOLs" | "NO EDGE — WAIT";
  action_side: "LONG" | "SHORT" | "WAIT";
  verdict_reason: string;
  divergence_pts: number;
  sharp: {
    long_usd: number;
    short_usd: number;
    total_usd: number;
    long_count: number;
    short_count: number;
    long_pct: number;
    dominant_side: "LONG" | "SHORT";
    avg_entry_px: number | null;
    chase_pct: number | null;
    chase_status: "BETTER ENTRY NOW" | "NEAR SHARP ENTRY" | "CHASING — RAN" | "NO SHARP DATA";
  };
  fade: {
    long_usd: number;
    short_usd: number;
    total_usd: number;
    long_count: number;
    short_count: number;
    long_pct: number;
  };
  total_usd: number;
  total_traders: number;
  liq_clusters: {
    long_flush_zones: LiqZone[];
    short_squeeze_zones: LiqZone[];
    total_long_liq_usd: number;
    total_short_liq_usd: number;
  };
  top_positions: Array<{
    trader: string;
    x_handle: string;
    address: string;
    cohort: "sharp" | "fade";
    side: "LONG" | "SHORT";
    size_usd: number;
    entry_px: number;
    liq_px: number | null;
    leverage: number;
    unrealized_pnl: number;
  }>;
}

export interface FreshMove {
  type: "NEW_OPEN" | "BIAS_FLIP" | "SIZE_UP" | "CLOSED";
  detected_at: string;
  address: string;
  display_name: string;
  x_handle: string;
  cohort: "sharp" | "fade";
  coin: string;
  side: "LONG" | "SHORT";
  prev_side?: "LONG" | "SHORT";
  size_usd: number;
  entry_px: number;
  leverage: number;
  delta_usd: number;
}

export interface ConvictionPosition extends Position {
  display_name: string;
  x_handle: string;
  address: string;
  cohort: "sharp" | "fade";
  closed_pnl: number;
}

export interface SnapshotMeta {
  updated_at: string;
  scan_duration_sec: number;
  wallets_in_universe: number;
  wallets_scanned: number;
  active_traders_with_positions: number;
  active_sharp_traders: number;
  active_fade_traders: number;
  total_open_notional_usd: number;
  sharp_open_notional_usd: number;
  fade_open_notional_usd: number;
  coins_tracked: number;
  has_prior_delta: boolean;
  fresh_moves_count: number;
  roster_stats?: {
    total_wallets: number;
    sharp_wallets: number;
    fade_wallets: number;
    screened_bots: number;
    named_kols: number;
    verified_x_handles: number;
  };
}

export interface KolSnapshot {
  meta: SnapshotMeta;
  coins: CoinAnalytics[];
  fresh_moves: FreshMove[];
  top_conviction_positions: ConvictionPosition[];
  sharp_kols: Trader[];
  fade_kols: Trader[];
}

export interface HealthStatus {
  status: "ok" | "degraded";
  last_run_at: string;
  last_run_ist: string;
  last_success_at: string;
  last_success_ist: string;
  source: string;
  schedule: string;
  scan_duration_sec: number;
  wallets_in_universe: number;
  wallets_scanned: number;
  active_traders: number;
  consecutive_failures: number;
  last_error: string | null;
}
