"""Valuation service: loads the promoted price model ONCE and answers predictions + reference-data queries.

Model choice at start-up (logged):
  * ml/artifacts/brokerzero_model_v3.joblib if it exists (only written when it beat the legacy model on the untouched test)
  * otherwise the legacy v2 artifact (ml/legacy/brokerzero_final_model_v2.joblib) through the legacy feature recipe.
Set PRICE_MODEL=legacy to force the backup model.
"""
from __future__ import annotations

import json
import logging
import math
import os
import sys
import threading
from datetime import date
from functools import lru_cache
from typing import Optional

import joblib
import numpy as np
import pandas as pd

from ml import config as C
from ml.data_pipeline import haversine_km, load_clean, normalize_city, normalize_locality
from ml.features import locality_tokens  # noqa: F401  (kept importable for unpickling helpers)

log = logging.getLogger("services.valuation")

# Legacy assumption adjustments (NOT learned from data; kept for backward compatibility and labelled as assumptions)
ADJ = {
    "ground_floor": -0.03, "top_floor": -0.015, "high_floor_max": 0.03,
    "per_open_side_above_2": 0.012, "hospital_max": 0.025, "hospital_decay_km": 1.2,
    "park_max": 0.03, "park_decay_km": 0.9, "planned_decay_km": 2.0,
    "planned": {"None": 0.0, "Hospital": 0.03, "Park": 0.025, "Metro": 0.06},
}
TRAIN_SQFT_RANGE = (250, 8000)
FACTOR_GROUPS = {
    "Locality price level": ["loc_med", "loc_shrunk", "loc_bhk_med", "loc_std", "loc_n_log", "loc_bhk_n", "loc_rel_size"],
    "Nearby listings' price level": ["n10_med", "n30_med", "n30_wavg", "n30_std", "n100_med", "d3_med", "d10_med", "nbr_bhk_med", "size_adj",
                                     "d1_cnt", "d3_cnt", "dmin", "d30"],
    "City price level": ["city_med", "city_p25", "city_p75", "city_n_log", "city_cat"],
    "Size (sq ft)": ["logsqft", "sqft_per_bhk"], "Bedrooms": ["bhk"],
    "Exact location": ["latitude", "longitude", "dist_center_km", "has_coords"],
    "Similar locality names": ["tok_mean", "tok_n_log"],
    "Construction status": ["under_construction", "resale"], "RERA registration": ["rera"], "Listed by": ["posted_by"],
}
TIER_TEXT = {
    "strong_locality": "Strong comparable data: 15+ listings in this locality.",
    "some_locality": "Moderate comparable data: 3-14 listings in this locality.",
    "nearby_only": "Limited data: very few listings in this locality; the estimate leans on nearby localities.",
    "sparse": "Very limited data: no listings in this locality and few nearby; treat the estimate as a rough guide.",
}


class ValuationError(ValueError):
    """Input problem the caller can fix (mapped to HTTP 422)."""


class ValuationService:
    def __init__(self):
        clean = load_clean()
        b = clean[(clean.source == "B_challenge") & (clean.impossible_reason.fillna("") == "") & ~clean.is_duplicate
                  & ~clean.outlier_flag.fillna("").isin(["suspicious_price", "locality_inconsistent"])]
        self.REF = b.reset_index(drop=True)
        self.SUPP = clean[(clean.source == "A_metro") & (clean.impossible_reason.fillna("") == "") & ~clean.is_duplicate].reset_index(drop=True)
        valid = self.REF[self.REF.coord_quality == "locality_level"]
        self.CITY_CENTER = valid.groupby("city")[["latitude", "longitude"]].median()
        self.LOC_CENTER = self.REF.dropna(subset=["latitude"]).groupby(["city", "locality"])[["latitude", "longitude"]].median()
        self.LOC_COUNT = self.REF.groupby(["city", "locality"]).size()
        self.legacy_card = json.loads(C.LEGACY_CARD.read_text()) if C.LEGACY_CARD.exists() else {}
        self.sources = json.loads(C.DATA_SOURCES.read_text()) if C.DATA_SOURCES.exists() else {}
        self._lock = threading.Lock()
        self._load_model()

    # ------------------------------------------------------------------ model loading
    def _load_model(self):
        force_legacy = os.environ.get("PRICE_MODEL", "").lower() == "legacy"
        if C.CURRENT_MODEL_FILE.exists() and not force_legacy:
            b = joblib.load(C.CURRENT_MODEL_FILE)
            self.kind, self.models, self.fb, self.card = "v3", b["models"], b["feature_builder"], b["card"]
            self.train_profile = b.get("train_profile", {})
            self.version = self.card["version"]
        else:
            sys.path.insert(0, str(C.LEGACY_DIR))
            b = joblib.load(C.LEGACY_MODEL)
            self.kind, self.legacy, self.card, self.train_profile = "legacy", b, self.legacy_card, {}
            self.version = "v2-legacy"
            raw = pd.read_csv(C.RAW_DATASET, low_memory=False)
            self.legacy_ref = raw[raw.source == "B_challenge"].reset_index(drop=True)
        log.info("price model loaded: %s", self.version)

    # ------------------------------------------------------------------ input resolution
    def cities(self) -> list[str]:
        return list(self.REF.city.value_counts().index)

    def resolve_city(self, city: str) -> str:
        c = normalize_city(city)
        if c in set(self.REF.city):
            return c
        lower = {x.lower(): x for x in self.REF.city.unique()}
        if c.lower() in lower:
            return lower[c.lower()]
        sugg = [x for x in self.cities() if x.lower().startswith(c.lower()[:3])][:5]
        raise ValuationError(f"Unknown city '{city}'. Use GET /api/cities." + (f" Did you mean: {', '.join(sugg)}?" if sugg else ""))

    def resolve_coords(self, city: str, locality: str, lat: Optional[float], lon: Optional[float]):
        notes = []
        if lat is not None and lon is not None:
            if city in self.CITY_CENTER.index:
                c = self.CITY_CENTER.loc[city]
                d = float(haversine_km(lat, lon, c.latitude, c.longitude))
                if d > C.COORD_MAX_KM_LARGE_REGION:
                    notes.append(f"The map pin is {d:.0f} km from {city}'s centre, so it was ignored.")
                else:
                    return lat, lon, "user_pin", notes
            else:
                return lat, lon, "user_pin", notes
        if (city, locality) in self.LOC_CENTER.index:
            r = self.LOC_CENTER.loc[(city, locality)]
            return float(r.latitude), float(r.longitude), "locality_centroid", notes
        return None, None, "none", notes

    # ------------------------------------------------------------------ prediction
    def _row(self, p: dict, city: str, loc: str, lat, lon) -> pd.DataFrame:
        cen = self.CITY_CENTER.loc[city] if city in self.CITY_CENTER.index else None
        dcen = float(haversine_km(lat, lon, cen.latitude, cen.longitude)) if (cen is not None and lat is not None) else np.nan
        return pd.DataFrame([{
            "city": city, "locality": loc, "locality_key": f"{city}|{loc}", "posted_by": (p.get("posted_by") or "Owner").title(),
            "sqft": float(p["sqft"]), "bhk": int(p["bhk"]), "resale": p.get("resale", 1), "under_construction": p.get("under_construction", 0),
            "rera": p.get("rera", 0), "latitude": lat if lat is not None else np.nan, "longitude": lon if lon is not None else np.nan,
            "dist_center_km": dcen,
        }])

    def _v3_predict(self, q: pd.DataFrame):
        X = self.fb.transform(q)
        logp = float(np.mean([m.predict_log_price(X) for m in self.models]))
        factors = self._factors(X)
        return logp, X, factors

    def _factors(self, X: pd.DataFrame) -> list[dict]:
        """Per-prediction contributions (LightGBM SHAP-style pred_contrib, log space) grouped into plain-language factors."""
        lgbm = [m for m in self.models if type(m.est).__name__ == "LGBMRegressor"]
        if not lgbm:
            return []
        contrib = np.mean([m.est.predict(m._enc(X), pred_contrib=True)[0] for m in lgbm], axis=0)
        names = list(X.columns)
        out = []
        for g, cols in FACTOR_GROUPS.items():
            v = float(sum(contrib[names.index(c)] for c in cols if c in names))
            if abs(v) >= 0.01:
                out.append({"factor": g, "effect_pct": round((math.exp(v) - 1) * 100, 1),
                            "direction": "raises" if v > 0 else "lowers"})
        out.sort(key=lambda r: -abs(r["effect_pct"]))
        return out[:5]

    def _legacy_predict(self, q: pd.DataFrame, p: dict):
        from nbr import multi_nbr
        ref = self.legacy_ref
        lkey = q.locality_key.iloc[0]
        city = q.city.iloc[0]
        cen = ref.groupby("city")[["latitude", "longitude"]].median()
        lat, lon = q.latitude.iloc[0], q.longitude.iloc[0]
        if pd.isna(lat):
            lat, lon = float(cen.loc[city].latitude), float(cen.loc[city].longitude)
        city_model = ref.drop_duplicates("city").set_index("city").city_model.to_dict()
        loc_keys = set(ref.locality_model.unique())
        qq = pd.DataFrame([{"locality_key": lkey, "bhk": int(p["bhk"]), "sqft": float(p["sqft"]), "latitude": lat, "longitude": lon}])
        nb = multi_nbr(qq, ref)
        row = {"city_model": city_model.get(city, "Other cities"), "posted_by": p.get("posted_by") or "Owner",
               "locality_model": lkey if lkey in loc_keys else f"{city}|other", "sqft": float(p["sqft"]), "logsqft": math.log(p["sqft"]),
               "bhk": int(p["bhk"]), "resale": p.get("resale", 1), "under_construction": p.get("under_construction", 0),
               "ready_to_move": 0 if p.get("under_construction") else 1, "rera": p.get("rera", 0), "latitude": lat, "longitude": lon,
               "dist_center_km": float(haversine_km(lat, lon, cen.loc[city].latitude, cen.loc[city].longitude))}
        X = pd.concat([pd.DataFrame([row]), nb.reset_index(drop=True)], axis=1)[self.legacy["features"]]
        return float(self.legacy["model"].predict(X)[0])

    def estimate(self, p: dict) -> dict:
        """Core model estimate (no buyer-specific verdict). `p` keys follow PredictIn."""
        if not (100 < float(p["sqft"]) < 20000):
            raise ValuationError("sqft must be between 100 and 20000")
        if not (1 <= int(p["bhk"]) <= 10):
            raise ValuationError("bhk must be between 1 and 10")
        city = self.resolve_city(p["city"])
        loc = normalize_locality(p.get("locality") or "", city)
        if not loc:
            raise ValuationError("locality is required")
        lat, lon, coords_src, notes = self.resolve_coords(city, loc, p.get("latitude"), p.get("longitude"))
        q = self._row(p, city, loc, lat, lon)
        n_loc = int(self.LOC_COUNT.get((city, loc), 0))
        warnings_ = list(notes)
        with self._lock:
            if self.kind == "v3":
                logp, X, factors = self._v3_predict(q)
                from ml.models import coverage_tier
                tier = str(coverage_tier(X)[0])
            else:
                logp, factors = self._legacy_predict(q, p), []
                tier = "strong_locality" if n_loc >= 15 else ("some_locality" if n_loc >= 3 else "sparse")
        base = math.exp(logp)
        if city not in getattr(getattr(self, "fb", None), "city_categories", {city}):
            warnings_.append(f"{city} has fewer than 30 training listings; the model treats it with other small cities.")
            tier = "sparse" if tier in ("nearby_only", "sparse") else tier
        out_of_range = not (TRAIN_SQFT_RANGE[0] <= float(p["sqft"]) <= TRAIN_SQFT_RANGE[1])
        if out_of_range:
            warnings_.append(f"Size is outside the {TRAIN_SQFT_RANGE[0]}-{TRAIN_SQFT_RANGE[1]} sq ft range the model was trained on.")
            tier = "sparse"
        if self.kind == "v3":
            t = self.card["intervals"]["tiers"][tier]
            cov = self.card["intervals"]["test_coverage"].get(tier, {})
            low_r, high_r, typical = t["low_ratio"], t["high_ratio"], t["typical_abs_pct_error"]
            label = t["reliability"] if not out_of_range else "Low"
            test_err, test_cov = cov.get("test_median_ape_pct"), cov.get("empirical_coverage_pct")
        else:
            low_r, high_r = self.legacy.get("fair_low", 0.69), self.legacy.get("fair_high", 1.70)
            typical = self.legacy_card.get("median_abs_pct_error", 21)
            label, test_err, test_cov = ("Medium" if n_loc >= 15 else "Low"), None, None
        loc_stats = self.REF[(self.REF.city == city) & (self.REF.locality == loc)].price_per_sqft
        city_stats = self.REF[self.REF.city == city].price_per_sqft
        return {
            "city": city, "locality": loc, "base_price": base, "low_ratio": low_r, "high_ratio": high_r, "tier": tier,
            "reliability": {
                "label": label, "basis": TIER_TEXT[tier], "coverage_tier": tier,
                "typical_error_pct": typical,
                "interval": "80% prediction interval (split-conformal, calibrated on held-out errors for this data-coverage tier)" if self.kind == "v3" else "legacy fixed 10th-90th percentile ratio range",
                "test_median_error_pct_for_tier": test_err, "test_interval_coverage_pct_for_tier": test_cov,
            },
            "comparable_basis": "strong" if tier == "strong_locality" else "limited",
            "factors": factors, "warnings": warnings_, "coords_from": coords_src, "listings_in_locality": n_loc,
            "locality_median_ppsf": float(loc_stats.median()) if len(loc_stats) >= 3 else None,
            "city_median_ppsf": float(city_stats.median()) if len(city_stats) else None,
            "model_version": self.version,
        }

    # ------------------------------------------------------------------ legacy-compatible /predict
    @staticmethod
    def adjustments(p: dict):
        out, mult = [], 1.0

        def add(label, pct):
            nonlocal mult
            if abs(pct) >= 0.0005:
                out.append({"factor": label, "pct": round(pct * 100, 1), "type": "assumption"})
                mult *= 1 + pct
        fl, tf, os_ = p.get("floor"), p.get("total_floors"), p.get("open_sides")
        if fl is not None and tf:
            rel = fl / max(tf, 1)
            if fl == 0:
                add("Ground floor", ADJ["ground_floor"])
            elif fl >= tf:
                add("Top floor", ADJ["top_floor"])
            elif tf >= 10 and rel > 0.5:
                add("High floor", ADJ["high_floor_max"] * rel)
        if os_ is not None:
            add(f"{os_} open sides", ADJ["per_open_side_above_2"] * (os_ - 2))
        if p.get("nearest_hospital_km") is not None:
            add("Hospital nearby", ADJ["hospital_max"] * math.exp(-p["nearest_hospital_km"] / ADJ["hospital_decay_km"]))
        if p.get("nearest_park_km") is not None:
            add("Park nearby", ADJ["park_max"] * math.exp(-p["nearest_park_km"] / ADJ["park_decay_km"]))
        return out, mult

    @staticmethod
    def _verdict(ask: float, ref: float, high: float, budget: Optional[float]) -> str:
        """Buy: asking <= reference x 1.03 and within budget. Negotiate: asking inside the 80% range. Walk away: above the range or > 10% over budget."""
        if budget and ask > budget * 1.10:
            return "Walk away"
        if ask > high:
            return "Walk away"
        if ask <= ref * 1.03:
            return "Buy" if (not budget or ask <= budget) else "Negotiate"
        return "Negotiate"

    def predict(self, p: dict) -> dict:
        """Verdict, market position and negotiation numbers use the MODEL estimate (before the optional assumption adjustments).
        `fair_price` / `fair_range` stay equal to the adjusted values for backward compatibility."""
        e = self.estimate(p)
        adj_list, mult = self.adjustments(p)
        base = e["base_price"]
        fair = base * mult
        m_low, m_high = base * e["low_ratio"], base * e["high_ratio"]
        low, high = fair * e["low_ratio"], fair * e["high_ratio"]
        planned = ADJ["planned"].get(p.get("planned_development") or "None", 0.0)
        upside = planned * math.exp(-p["planned_distance_km"] / ADJ["planned_decay_km"]) if planned and p.get("planned_distance_km") is not None else 0.0
        ask, budget = float(p["asking_price"]), p.get("budget")
        ratio = ask / base
        conf = e["reliability"]["label"]
        verdict = self._verdict(ask, base, m_high, budget)
        verdict_adj = self._verdict(ask, fair, high, budget)
        reasons = [f"Asking price is {abs(ratio - 1) * 100:.0f}% {'above' if ratio > 1 else 'below'} the model estimate (₹{base / 1e5:.1f} lakh). "
                   f"The verdict uses this model estimate, before your optional assumptions."]
        if verdict == "Buy":
            reasons.append("Asking price is at or near the model estimate.")
        elif verdict == "Negotiate":
            reasons.append("Asking price is above the model estimate but inside the 80% range, so there is room to negotiate.")
        else:
            reasons.append("Asking price is above the upper end of the model's 80% range; better value is likely elsewhere." if ask > m_high
                           else "Asking price is more than 10% over your budget.")
        if budget and ask > budget and verdict != "Walk away":
            reasons.append("It is over your budget, so negotiate it down.")
        if verdict_adj != verdict:
            reasons.append(f"If your optional assumptions (floor, open sides, nearby hospital/park) hold, the verdict would be {verdict_adj}. Those are assumptions, not learned effects.")
        unusual = ratio < 0.4 or ratio > 2.5
        warnings_ = list(e["warnings"])
        if unusual:
            warnings_.append("Asking price looks unusual for this area. Check the listing for data-entry errors before relying on the verdict.")
        if conf == "Low":
            reasons.append("Reliability is low: few similar listings in this area. Treat this as a rough guide.")
        if upside > 0:
            reasons.append(f"A planned {str(p.get('planned_development')).lower()} nearby could add about {upside * 100:.1f}% over time (assumption, not included in the fair price).")
        walk_away = min(budget, base * 1.10) if budget else base * 1.10
        rel = e["reliability"]
        rnd = lambda x: round(x, -3)
        return {
            "verdict": verdict, "verdict_basis": "model_estimate", "verdict_if_assumptions_hold": verdict_adj, "reasons": reasons, "confidence": conf,
            "data_quality": {"High": "Good", "Medium": "Fair", "Low": "Limited"}.get(conf, "Limited"),
            "market_position": "Below market" if ratio < 0.95 else ("Fair" if ratio <= 1.05 else "Above market"),
            "unusual_asking_price": unusual,
            "valuation_date": date.today().isoformat(),
            "comparable_records_in_locality": e["listings_in_locality"],
            "model_estimate": rnd(base), "model_range": [rnd(m_low), rnd(m_high)],
            "model_price_per_sqft": round(rnd(base) / float(p["sqft"])),
            "adjusted_estimate": rnd(fair), "adjustment_total_pct": round((mult - 1) * 100, 1),
            "fair_price": rnd(fair), "fair_range": [rnd(low), rnd(high)],
            "price_per_sqft": round(rnd(fair) / float(p["sqft"])),
            "breakdown": {"base_model_price": rnd(base), "adjustments": adj_list, "final_fair_price": rnd(fair),
                          "possible_future_upside_pct": round(upside * 100, 1)},
            "negotiation": {"opening_offer": rnd(min(ask, base * 0.88)), "target_price": rnd(min(ask, base)),
                            "walk_away_price": rnd(walk_away), "possible_saving": rnd(max(ask - base, 0)), "basis": "model_estimate"},
            "reliability": rel,
            "comparable_basis": e["comparable_basis"],
            "main_factors": e["factors"],
            "locality_context": {"locality": e["locality"], "city": e["city"], "listings_in_locality": e["listings_in_locality"],
                                 "locality_median_ppsf": e["locality_median_ppsf"], "city_median_ppsf": e["city_median_ppsf"],
                                 "source": "asking prices from listings in the BrokerZero dataset"},
            "limitations": [
                "Trained on asking prices from public listings, not registered sale prices; actual deals usually close below asking.",
                "The listing data has no dates, so the estimate reflects the period the data was collected, not today's market.",
                "Floor, open sides, hospital/park and planned-development effects are assumptions, not learned from data.",
                "Title, RERA status, legal clearances and the physical condition of the property are not checked.",
                f"Typical error for this level of data coverage is about {rel['typical_error_pct']}% (measured on held-out listings).",
            ],
            "warnings": warnings_,
            "model_version": e["model_version"],
            "data_notes": {"coordinates_from": e["coords_from"], "listings_in_locality": e["listings_in_locality"],
                           "disclaimer": "Estimate from public listing data (asking prices), not a valuation or a guaranteed market price. Verify title, RERA and legal status."},
        }


@lru_cache(maxsize=1)
def get_valuation_service() -> ValuationService:
    return ValuationService()
