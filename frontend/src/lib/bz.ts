// BrokerZero types (mirroring the backend responses used by the UI), auth store and local-storage helpers.
import { useEffect, useState, useSyncExternalStore } from "react";
import { ApiError, setAuthTokenGetter } from "@/lib/api";

// ------------------------------------------------------------------ types
export interface PredictBody {
  city: string; locality: string; sqft: number; bhk: number; asking_price: number;
  budget?: number; latitude?: number; longitude?: number; resale?: number; under_construction?: number; rera?: number;
  floor?: number; total_floors?: number; open_sides?: number; nearest_hospital_km?: number; nearest_park_km?: number;
  planned_development?: "None" | "Hospital" | "Park" | "Metro"; planned_distance_km?: number;
}
export interface Factor { factor: string; effect_pct: number; direction: string }
export interface Adjustment { factor: string; pct: number; type?: string }
export interface Reliability { label: string; basis: string; typical_error_pct: number; coverage_tier?: string }
export interface CityIndex { available: boolean; reason?: string; hpi_city?: string; latest_quarter?: string; latest_index?: number; yoy_change_pct?: number | null; source?: string; note?: string }
export interface PredictResult {
  model_estimate: number; model_range: [number, number]; model_price_per_sqft: number;
  adjusted_estimate: number; adjustment_total_pct: number; fair_price: number; fair_range: [number, number]; price_per_sqft: number;
  verdict: string; verdict_if_assumptions_hold?: string; reasons: string[]; market_position: string; data_quality: string; confidence: string;
  reliability: Reliability; comparable_records_in_locality: number;
  breakdown: { base_model_price: number; adjustments: Adjustment[]; final_fair_price: number; possible_future_upside_pct: number };
  main_factors: Factor[]; negotiation: { opening_offer: number; target_price: number; walk_away_price: number; possible_saving: number };
  limitations: string[]; warnings: string[]; unusual_asking_price: boolean | string | null; city_price_index?: CityIndex;
  model_version: string; valuation_date: string; locality_context: { locality: string; city: string; listings_in_locality: number };
}
export interface Comparable { locality: string; sqft: number; bhk: number; price: number; price_per_sqft: number; why_similar: string; type?: string; distance_km?: number | null }
export interface ComparablesResp { comparables: Comparable[]; count_candidates: number; note?: string }
export interface DistributionResp { scope: string; records: number; median?: number; p25?: number; p75?: number; histogram?: { from: number; to: number; count: number }[] }
export interface SearchHit { label: string; city: string; locality: string; listings: number }
export interface Metrics { median_ape_pct: number; within_20pct: number; r2_price: number; within_10pct?: number; within_30pct?: number }
export interface Meta {
  coverage: { cities: number; localities: number; listings: number }; price_type: string; data_dates: string; model_version: string;
  model: { algorithm?: string; target?: string; test_rows?: number; test_metrics?: { all: Metrics; unseen_locality?: Metrics }; legacy_retrained_test_metrics?: { all: Metrics } };
  sources?: { sources?: { name?: string; title?: string; url?: string }[] } | Record<string, unknown>;
}
export interface HistoryTurn { turn: number; buyer_offer: number | null; buyer_message: string; seller_message: string; seller_price: number; action: string; coaching: string[] }
export interface NegSession {
  session_id: string; personality: string; personality_label: string; asking_price: number; fair_price_estimate: number; current_seller_price: number;
  turn: number; max_turns: number; status: string; final_price: number | null; savings_vs_asking: number | null; savings_pct: number | null;
  result: { score: number; grade: string; summary: string } | null; history: HistoryTurn[];
}
export interface ReplayResp {
  rounds: { round: number; what_happened: string; coaching: string[] }[];
  summary: { opening_offer: number | null; final_price: number | null; savings_vs_asking: number | null; buyer_total_concession: number; seller_total_concession: number };
  lessons: { round: number; tip: string }[];
}
export interface User { id: string; email: string; name?: string | null }
export interface SavedItem { id: string; label?: string; inputs: PredictBody; result: PredictResult; created_at: string }

export const SAMPLE: PredictBody = {
  city: "Bangalore", locality: "whitefield", sqft: 1200, bhk: 2, asking_price: 7_500_000, budget: 8_000_000,
  floor: 8, total_floors: 15, open_sides: 3, nearest_hospital_km: 0.8, nearest_park_km: 0.5,
};

// Remove empty optionals before sending.
export function cleanBody(b: PredictBody): PredictBody {
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(b)) {
    if (v === undefined || v === null || v === "" || (typeof v === "number" && isNaN(v))) continue;
    if (k === "planned_development" && v === "None") continue;
    out[k] = v;
  }
  return out as unknown as PredictBody;
}

export function errMsg(e: unknown): string {
  if (e instanceof ApiError) {
    const d = (e.body as { detail?: unknown } | null)?.detail;
    if (typeof d === "string") return d;
    if (Array.isArray(d)) return d.map((x: { loc?: string[]; msg?: string }) => `${(x.loc || []).slice(-1)[0] ?? "field"}: ${x.msg}`).join("; ");
    if (e.status >= 500) return "The service had a problem. Please try again in a moment.";
    return `Request failed (${e.status}).`;
  }
  return "Could not reach the service. Check your connection and try again.";
}

// Shows "waking the service" when a call is slow.
export function useSlow(active: boolean, ms = 4000): boolean {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    if (!active) { setSlow(false); return; }
    const t = setTimeout(() => setSlow(true), ms);
    return () => clearTimeout(t);
  }, [active, ms]);
  return slow;
}

// ------------------------------------------------------------------ local storage
function read<T>(key: string, fallback: T): T {
  try { const v = localStorage.getItem(key); return v ? (JSON.parse(v) as T) : fallback; } catch { return fallback; }
}
function write(key: string, v: unknown) { try { localStorage.setItem(key, JSON.stringify(v)); } catch { /* storage full or blocked */ } }

export interface Recent { city: string; locality: string; sqft: number; bhk: number }
export const store = {
  recent: () => read<Recent[]>("bz_recent", []),
  addRecent: (r: Recent) => {
    const list = store.recent().filter((x) => !(x.city === r.city && x.locality === r.locality && x.sqft === r.sqft && x.bhk === r.bhk));
    write("bz_recent", [r, ...list].slice(0, 5));
  },
  lastProperty: () => read<PredictBody | null>("bz_last_property", null),
  setLastProperty: (p: PredictBody) => write("bz_last_property", p),
  lastEstimate: () => read<{ model_estimate: number; walk_away_price: number; key: string } | null>("bz_last_estimate", null),
  setLastEstimate: (v: { model_estimate: number; walk_away_price: number; key: string }) => write("bz_last_estimate", v),
  compare: () => read<PredictBody[]>("bz_compare", []),
  addCompare: (p: PredictBody): number => {
    const list = store.compare().filter((x) => JSON.stringify(x) !== JSON.stringify(p));
    const next = [...list, p].slice(-3);
    write("bz_compare", next);
    return next.length;
  },
};
export const propKey = (p: PredictBody) => `${p.city}|${p.locality}|${p.sqft}|${p.bhk}|${p.asking_price}`;

// ------------------------------------------------------------------ auth store
interface AuthState { token: string | null; user: User | null; modalOpen: boolean }
let auth: AuthState = { token: read<string | null>("bz_token", null), user: read<User | null>("bz_user", null), modalOpen: false };
const subs = new Set<() => void>();
const emit = () => subs.forEach((f) => f());
setAuthTokenGetter(async () => auth.token);

export const authStore = {
  subscribe: (f: () => void) => { subs.add(f); return () => { subs.delete(f); }; },
  get: () => auth,
  signIn: (token: string, user: User) => { auth = { ...auth, token, user, modalOpen: false }; write("bz_token", token); write("bz_user", user); emit(); },
  signOut: () => { auth = { ...auth, token: null, user: null }; localStorage.removeItem("bz_token"); localStorage.removeItem("bz_user"); emit(); },
  openModal: () => { auth = { ...auth, modalOpen: true }; emit(); },
  closeModal: () => { auth = { ...auth, modalOpen: false }; emit(); },
};
export const useAuth = () => useSyncExternalStore(authStore.subscribe, authStore.get);

// PDF download (binary response, so it cannot go through the JSON helpers).
export async function downloadReport(body: PredictBody): Promise<void> {
  const res = await fetch("/api/report", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cleanBody(body)) });
  if (!res.ok) throw new ApiError(res.status, await res.json().catch(() => null));
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = `BrokerZero_${body.locality.replace(/\s+/g, "_")}_report.pdf`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}
