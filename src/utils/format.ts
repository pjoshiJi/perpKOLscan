export function fmtUsd(n: number | null | undefined, compact = true): string {
  if (n === null || n === undefined || Number.isNaN(n)) return "—";
  const sign = n < 0 ? "-" : "";
  const abs = Math.abs(n);
  if (compact) {
    if (abs >= 1_000_000) return `${sign}$${(abs / 1_000_000).toFixed(2)}M`;
    if (abs >= 1_000) return `${sign}$${(abs / 1_000).toFixed(1)}K`;
  }
  return `${sign}$${abs.toLocaleString("en-US", { maximumFractionDigits: 0 })}`;
}

export function fmtSignedUsd(n: number | null | undefined): string {
  if (n === null || n === undefined || Number.isNaN(n)) return "—";
  const prefix = n > 0 ? "+" : "";
  return prefix + fmtUsd(n, true);
}

export function fmtPrice(px: number | null | undefined): string {
  if (px === null || px === undefined || px <= 0 || Number.isNaN(px)) return "—";
  if (px >= 1000) return "$" + px.toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  if (px >= 10) return "$" + px.toFixed(2);
  if (px >= 0.5) return "$" + px.toFixed(4);
  return "$" + px.toFixed(6);
}

export function shortAddr(addr: string): string {
  if (!addr || addr.length < 12) return addr;
  return `${addr.slice(0, 6)}...${addr.slice(-4)}`;
}

export function formatUtcAndIst(iso: string): string {
  if (!iso) return "No timestamp";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  const ist = new Intl.DateTimeFormat("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
  }).format(d);
  return `${ist} IST`;
}

export function isStale(iso: string, maxHours = 36): boolean {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return false;
  return (Date.now() - d.getTime()) > maxHours * 3600 * 1000;
}
