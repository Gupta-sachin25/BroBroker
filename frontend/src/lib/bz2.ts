// Types for the Prompt 2 screens (mirror backend responses).
export interface HistoryResp { city: string; hpi_city?: string; base?: string; data_type?: string; city_index: { quarter: string; index: number }[]; yoy_change_pct?: number | null; source?: string; note?: string }
export interface TrendResp { city_median_ppsf: number; nearby_localities: { locality: string; median_ppsf: number; listings: number }[]; scope?: string; unit?: string; note?: string }
export interface TypesResp { scope: string; unit: string; note?: string; groups: { group: string; median_ppsf: number; records: number }[]; by_status?: { group: string; median_ppsf: number; records: number }[] }
export interface Distribution { scope: string; records: number; unit?: string; p25?: number; median?: number; p75?: number; histogram?: { from: number; to: number; count: number }[] }
export interface CompareItem {
  city: string; locality: string; sqft: number; bhk: number; asking_price: number; model_estimate: number; model_range: [number, number];
  adjusted_estimate: number; unit_rate_model: number; asking_price_per_sqft: number; market_position: string; verdict: string;
  data_quality: string; reliability: string; listings_in_locality: number; unusual_asking_price: boolean | string | null;
}
export interface CompareResp { items: CompareItem[]; ranges_overlap: boolean; how_to_read: string; model_version?: string }
export interface InvestBody {
  price: number; down_payment_pct: number; loan_rate_pct: number; tenure_years: number; stamp_duty_pct: number; registration_pct: number;
  monthly_rent?: number; annual_maintenance_pct: number; target_gross_yield_pct: number; horizon_years: number;
  appreciation_conservative_pct: number; appreciation_base_pct: number; appreciation_optimistic_pct: number;
}
export interface Scenario { assumed_appreciation_pct_per_year: number; value_after_horizon: number; net_gain_before_loan_interest: number; roi_on_price_pct: number }
export interface InvestResp {
  loan_amount: number; emi_per_month: number; total_interest: number; upfront_cost: number; holding_cost_per_year: number;
  required_annual_rent_for_target_gross_yield: number; gross_yield_pct?: number | null; net_yield_pct?: number | null;
  scenarios: { conservative: Scenario; base: Scenario; optimistic: Scenario }; note: string;
}
export interface ChatResp { session_id: string; reply: string; model: string }
