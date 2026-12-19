// Indian number formatting used everywhere. Never show raw floats.
const grp = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });

export function inrShort(v: number | null | undefined): string {
  if (v === null || v === undefined || !isFinite(v)) return "Not available";
  const a = Math.abs(v);
  if (a >= 1e7) return `₹${(v / 1e7).toFixed(2)} Cr`;
  if (a >= 1e5) return `₹${(v / 1e5).toFixed(1)} L`;
  return `₹${grp.format(v)}`;
}

export function inrFull(v: number | null | undefined): string {
  if (v === null || v === undefined || !isFinite(v)) return "Not available";
  return `₹${grp.format(Math.round(v))}`;
}

export function ppsf(v: number | null | undefined): string {
  if (v === null || v === undefined || !isFinite(v)) return "Not available";
  return `₹${grp.format(Math.round(v))} / sq ft`;
}

export function num(v: number | null | undefined): string {
  if (v === null || v === undefined || !isFinite(v)) return "Not available";
  return grp.format(Math.round(v));
}

export function pct(v: number | null | undefined, digits = 1, signed = false): string {
  if (v === null || v === undefined || !isFinite(v)) return "Not available";
  const s = v.toFixed(digits);
  return `${signed && v > 0 ? "+" : ""}${s}%`;
}

export function titleCase(s: string | null | undefined): string {
  return (s || "").replace(/\b\w/g, (c) => c.toUpperCase());
}
