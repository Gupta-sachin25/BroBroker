"""Reference-data queries over the cleaned listing dataset (asking prices). Shared by the API and the assistant."""
from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd

from ml.data_pipeline import haversine_km, normalize_locality
from services.valuation import ValuationService


def scope(svc: ValuationService, city: str, locality: Optional[str], min_n: int = 15):
    d = svc.REF[svc.REF.city == city]
    if locality:
        dl = d[d.locality == normalize_locality(locality, city)]
        if len(dl) >= min_n:
            return dl, "locality"
        return d, f"city (fewer than {min_n} listings in this locality)"
    return d, "city"


def localities(svc, city: str, min_listings: int = 5):
    s = svc.LOC_COUNT[svc.LOC_COUNT.index.get_level_values(0) == city]
    s = s[s >= min_listings].sort_values(ascending=False)
    return [{"locality": k[1], "listings": int(n)} for k, n in s.items()]


def price_trend(svc, city: str):
    d = svc.REF[svc.REF.city == city]
    top = d.groupby("locality").price_per_sqft.agg(["median", "count"]).query("count >= 15").sort_values("count", ascending=False).head(8)
    return {"city_median_ppsf": float(d.price_per_sqft.median()) if len(d) else None,
            "nearby_localities": [{"locality": i, "median_ppsf": float(r["median"]), "listings": int(r["count"])} for i, r in top.iterrows()],
            "note": "Snapshot of asking prices; the source data has no dates, so this is not a time series."}


def search(svc, q: str, limit: int = 10):
    ql = q.strip().lower()
    if len(ql) < 2:
        return []
    g = svc.LOC_COUNT.reset_index()
    g.columns = ["city", "locality", "listings"]
    m = g[g.locality.str.contains(ql, regex=False) | g.city.str.lower().str.contains(ql, regex=False)]
    m = m.sort_values("listings", ascending=False).head(limit)
    return [{"label": f"{r.locality.title()}, {r.city}", "city": r.city, "locality": r.locality, "listings": int(r.listings)} for r in m.itertuples()]


def comparables(svc, city: str, locality: str, sqft: float, bhk: int, latitude=None, longitude=None, n: int = 6):
    loc = normalize_locality(locality, city)
    lat, lon, src, _ = svc.resolve_coords(city, loc, latitude, longitude)
    d = svc.REF[(svc.REF.city == city) & (svc.REF.bhk.between(bhk - 1, bhk + 1))].copy()
    d["size_diff"] = (d.sqft - sqft).abs() / sqft
    if lat is not None:
        d["km"] = haversine_km(lat, lon, d.latitude.values, d.longitude.values)
    else:
        d["km"] = np.nan
    d.loc[d["km"].isna() & (d.locality == loc), "km"] = 0.0
    d = d[(d.size_diff <= 0.35) & (d["km"] <= 15)]
    d["score"] = d["km"].fillna(0) + d.size_diff * 10 + (d.bhk != bhk) * 3 - (d.locality == loc) * 2
    top = d.sort_values("score").head(n)
    out = []
    for r in top.itertuples():
        why = [f"{r.km:.1f} km away"]
        why.append("same BHK" if r.bhk == bhk else f"{int(r.bhk)} BHK (one off)")
        why.append(f"area within {r.size_diff * 100:.0f}% of yours")
        if r.locality == loc:
            why.append("same locality")
        out.append({"locality": r.locality, "sqft": float(r.sqft), "bhk": int(r.bhk), "price": float(r.price), "price_per_sqft": round(float(r.price_per_sqft)),
                    "distance_km": round(float(r.km), 2) if pd.notna(r.km) else None, "resale": int(r.resale) if pd.notna(r.resale) else None,
                    "type": "Listing (asking price)", "why_similar": ", ".join(why)})
    return {"count_candidates": int(len(d)), "comparables": out, "coordinates_from": src, "note": "Asking prices from listings, not registered transactions."}


def distribution(svc, city: str, locality: Optional[str] = None, bins: int = 10):
    d, sc = scope(svc, city, locality)
    v = d.price_per_sqft.values
    if len(v) == 0:
        return {"scope": sc, "records": 0, "histogram": []}
    lo, hi = np.percentile(v, [1, 99])
    vv = v[(v >= lo) & (v <= hi)]
    counts, edges = np.histogram(vv, bins=bins)
    q1, med, q3 = np.percentile(v, [25, 50, 75])
    iqr = q3 - q1
    return {"scope": sc, "records": int(len(v)), "unit": "INR per sq ft (asking)", "p25": float(q1), "median": float(med), "p75": float(q3),
            "outliers": int(((v < q1 - 1.5 * iqr) | (v > q3 + 1.5 * iqr)).sum()),
            "histogram": [{"from": float(edges[i]), "to": float(edges[i + 1]), "count": int(counts[i])} for i in range(len(counts))],
            "note": "Histogram clips the lowest and highest 1% of prices."}


def property_types(svc, city: str, locality: Optional[str] = None):
    d, sc = scope(svc, city, locality, 30)
    g = d.assign(g=d.bhk.clip(upper=5)).groupby("g").price_per_sqft.agg(["median", "count"]).reset_index()
    status = d.assign(s=np.where(d.under_construction == 1, "Under construction", np.where(d.resale == 1, "Resale", "New (ready)"))).groupby("s").price_per_sqft.agg(["median", "count"])
    return {"scope": sc, "unit": "INR per sq ft (asking)", "note": "The source data has no flat/plot/villa field, so groups are BHK sizes and construction status.",
            "groups": [{"group": (f"{int(r.g)} BHK" if r.g < 5 else "5+ BHK"), "median_ppsf": float(r["median"]), "records": int(r["count"])} for _, r in g.iterrows() if r["count"] >= 5],
            "by_status": [{"group": i, "median_ppsf": float(r["median"]), "records": int(r["count"])} for i, r in status.iterrows() if r["count"] >= 5]}


def facts(svc, city: str, locality: Optional[str] = None):
    dist, pt = distribution(svc, city, locality), property_types(svc, city, locality)
    card = svc.card
    tm = card.get("test_metrics", {}).get("all", {})
    return {"scope": dist["scope"], "records": dist["records"], "median_ppsf": dist.get("median"), "p25_ppsf": dist.get("p25"), "p75_ppsf": dist.get("p75"),
            "by_bhk": pt["groups"], "by_status": pt["by_status"],
            "model": {"version": svc.version, "test_median_abs_pct_error": tm.get("median_ape_pct", card.get("median_abs_pct_error")),
                      "test_within_20pct": tm.get("within_20pct", card.get("within_20pct"))},
            "why_a_range": "No model is exact on listing data; the range is an 80% prediction interval calibrated on held-out listings with similar data coverage.",
            "price_type": "Asking prices (listings), not registered transactions.", "data_dates": "No dates in the source files.",
            "rules": ["Do not invent amenities, legal status or future appreciation.", "Say when data is missing."]}
