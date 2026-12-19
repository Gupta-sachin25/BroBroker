// Types for the Prompt 3 screens (mirror backend responses).
export interface Place { name: string; distance_km: number; latitude: number; longitude: number }
export type PlaceKind = "schools" | "hospitals" | "parks" | "transit" | "shopping";
export interface AmenitiesResp {
  available: boolean; reason?: string; radius_km?: number; source?: string; distance_note?: string; coverage_note?: string;
  counts?: Partial<Record<PlaceKind, number>>; places?: Partial<Record<PlaceKind, Place[]>>; nearest_km?: Partial<Record<PlaceKind, number | null>>;
}
export interface HeatLocality { locality: string; median_ppsf: number; listings: number; latitude?: number | null; longitude?: number | null; band: number }
export interface HeatmapResp { city: string; available: boolean; reason?: string; unit?: string; bands?: string; min_listings?: number; note?: string; localities: HeatLocality[] }
export interface LocalityScoreResp {
  city: string; locality: string; score: number | null; inputs: Record<string, { score: number; detail: string }>;
  missing_inputs: string[]; formula: string; coordinates_from?: string; note?: string;
}
export interface ChecklistResp { saved_id: string; items: Record<string, boolean>; done: number; total: number; disclaimer: string }
