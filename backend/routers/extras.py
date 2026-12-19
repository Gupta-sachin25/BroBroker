"""Location + comparison endpoints: /amenities, /compare, /heatmap, /locality-score.
Nothing here is invented: places come from OpenStreetMap (Overpass) at request time; if that fails we say so."""
from __future__ import annotations

import logging
import math
import time
from typing import Optional

import httpx
import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from lib.rate_limit import RateLimiter
from ml.data_pipeline import haversine_km, normalize_locality
from models.valuation import PredictIn
from services.valuation import ValuationError, get_valuation_service

log = logging.getLogger("routers.extras")
router = APIRouter(tags=["location"])

OVERPASS_URLS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]
CATEGORIES = {
    "schools": ['["amenity"="school"]'],
    "hospitals": ['["amenity"="hospital"]'],
    "parks": ['["leisure"="park"]'],
    "transit": ['["railway"~"station|subway_entrance|halt"]', '["highway"="bus_stop"]', '["public_transport"="station"]'],
    "shopping": ['["shop"~"mall|supermarket"]'],
}
_CACHE: dict[tuple, tuple[float, dict]] = {}
CACHE_TTL = 24 * 3600
_amen_limit = RateLimiter(max_requests=30, window_seconds=60)


def _svc():
    return get_valuation_service()


def _city(city: str) -> str:
    try:
        return _svc().resolve_city(city)
    except ValuationError as e:
        raise HTTPException(422, str(e))


def _fetch_overpass(lat: float, lon: float, radius_m: int) -> list[dict]:
    parts = [f"nwr(around:{radius_m},{lat},{lon}){f};" for fs in CATEGORIES.values() for f in fs]
    q = f"[out:json][timeout:8];({''.join(parts)});out center 400;"
    last = None
    for url in OVERPASS_URLS:
        try:
            r = httpx.post(url, data={"data": q}, timeout=10.0, headers={"User-Agent": "BroBroker/3.0"})
            r.raise_for_status()
            return r.json().get("elements", [])
        except Exception as exc:
            last = exc
    raise RuntimeError(type(last).__name__)


def _classify(tags: dict) -> Optional[str]:
    if tags.get("amenity") == "school":
        return "schools"
    if tags.get("amenity") == "hospital":
        return "hospitals"
    if tags.get("leisure") == "park":
        return "parks"
    if tags.get("railway") in ("station", "subway_entrance", "halt") or tags.get("highway") == "bus_stop" or tags.get("public_transport") == "station":
        return "transit"
    if tags.get("shop") in ("mall", "supermarket"):
        return "shopping"
    return None


def amenities_for(lat: float, lon: float, radius_km: float = 2.0) -> dict:
    key = (round(lat, 3), round(lon, 3), round(radius_km, 1))
    hit = _CACHE.get(key)
    if hit and time.time() - hit[0] < CACHE_TTL:
        return hit[1]
    try:
        els = _fetch_overpass(lat, lon, int(radius_km * 1000))
    except Exception as exc:
        return {"available": False, "reason": f"Nearby places are unavailable right now ({exc}). Nothing is shown rather than guessing.",
                "source": "OpenStreetMap (Overpass API)"}
    out = {k: [] for k in CATEGORIES}
    seen = set()
    for e in els:
        c = e.get("center") or e
        if "lat" not in c:
            continue
        cat = _classify(e.get("tags", {}))
        if not cat:
            continue
        name = (e.get("tags", {}).get("name") or "").strip() or "(unnamed)"
        d = float(haversine_km(lat, lon, c["lat"], c["lon"]))
        if d > radius_km or (cat, name, round(c["lat"], 4), round(c["lon"], 4)) in seen:
            continue
        seen.add((cat, name, round(c["lat"], 4), round(c["lon"], 4)))
        out[cat].append({"name": name, "distance_km": round(d, 2), "latitude": c["lat"], "longitude": c["lon"]})
    res = {"available": True, "radius_km": radius_km, "source": "OpenStreetMap contributors (Overpass API)",
           "distance_note": "Straight-line distances, approximate. No travel times are estimated.",
           "coverage_note": "OpenStreetMap coverage varies by area; an empty list can mean unmapped, not absent.",
           "counts": {k: len(v) for k, v in out.items()},
           "places": {k: sorted(v, key=lambda x: x["distance_km"])[:8] for k, v in out.items()},
           "nearest_km": {k: (min(x["distance_km"] for x in v) if v else None) for k, v in out.items()}}
    if len(_CACHE) > 500:
        _CACHE.clear()
    _CACHE[key] = (time.time(), res)
    return res


def _centre(city: str, locality: Optional[str], lat, lon):
    if lat is not None and lon is not None:
        return float(lat), float(lon), "user_pin"
    if locality:
        la, lo, src, _ = _svc().resolve_coords(city, normalize_locality(locality, city), None, None)
        if la is not None:
            return la, lo, src
    return None, None, "none"


@router.get("/amenities", dependencies=[Depends(_amen_limit)])
async def amenities(latitude: float = Query(ge=6, le=37.5), longitude: float = Query(ge=68, le=98), radius_km: float = Query(2.0, gt=0, le=5)):
    return await run_in_threadpool(amenities_for, latitude, longitude, radius_km)


class CompareIn(BaseModel):
    properties: list[PredictIn] = Field(min_length=2, max_length=3)


@router.post("/compare")
async def compare(req: CompareIn):
    svc, items = _svc(), []
    for p in req.properties:
        try:
            r = await run_in_threadpool(svc.predict, p.model_dump())
        except ValuationError as e:
            raise HTTPException(422, f"{p.locality}: {e}")
        items.append({"city": r["locality_context"]["city"], "locality": r["locality_context"]["locality"], "sqft": p.sqft, "bhk": p.bhk,
                      "asking_price": p.asking_price, "model_estimate": r["model_estimate"], "model_range": r["model_range"],
                      "adjusted_estimate": r["adjusted_estimate"], "unit_rate_model": r["model_price_per_sqft"],
                      "asking_price_per_sqft": round(p.asking_price / p.sqft), "market_position": r["market_position"], "verdict": r["verdict"],
                      "data_quality": r["data_quality"], "reliability": r["confidence"], "listings_in_locality": r["comparable_records_in_locality"],
                      "unusual_asking_price": r["unusual_asking_price"]})
    lo, hi = max(i["model_range"][0] for i in items), min(i["model_range"][1] for i in items)
    return {"items": items, "ranges_overlap": lo <= hi,
            "how_to_read": "Compare the gap between asking price and model estimate, unit rate, data quality and listing count. "
                           + ("The estimate ranges overlap, so small differences are not meaningful. " if lo <= hi else "")
                           + "Fewer locality listings mean a less reliable estimate. All figures come from asking prices, not registered sales.",
            "model_version": svc.version}


@router.get("/heatmap")
async def heatmap(city: str, min_listings: int = Query(15, ge=5, le=200)):
    svc, c = _svc(), _city(city)
    d = svc.REF[svc.REF.city == c]
    g = d.groupby("locality").agg(median_ppsf=("price_per_sqft", "median"), listings=("price_per_sqft", "size"))
    g = g[g.listings >= min_listings]
    if g.empty:
        return {"city": c, "available": False, "reason": f"No locality in {c} has {min_listings}+ listings.", "localities": []}
    cen = svc.LOC_CENTER
    rows = []
    qs = np.quantile(g.median_ppsf, [0.2, 0.4, 0.6, 0.8])
    for loc, r in g.iterrows():
        if (c, loc) not in cen.index:
            continue
        ce = cen.loc[(c, loc)]
        rows.append({"locality": loc, "median_ppsf": round(float(r.median_ppsf)), "listings": int(r.listings), "latitude": float(ce.latitude),
                     "longitude": float(ce.longitude), "band": int(np.searchsorted(qs, r.median_ppsf, side="right") + 1)})
    return {"city": c, "available": True, "unit": "median asking price, INR per sq ft", "bands": "1 = lowest fifth, 5 = highest fifth of localities shown",
            "min_listings": min_listings, "note": "Snapshot of asking prices; the source data has no dates, so this is not a trend.",
            "localities": sorted(rows, key=lambda x: -x["median_ppsf"])}


def _lin(x, lo, hi):  # 100 at lo, 0 at hi
    return float(max(0.0, min(100.0, 100.0 * (hi - x) / (hi - lo))))


@router.get("/locality-score")
async def locality_score(city: str, locality: str, latitude: Optional[float] = None, longitude: Optional[float] = None):
    svc, c = _svc(), _city(city)
    loc = normalize_locality(locality, c)
    lat, lon, src = _centre(c, loc, latitude, longitude)
    formula = "Equal-weight average of six 0-100 inputs: transit access, schools within 2 km, hospitals within 2 km, parks within 2 km, affordability vs city median, data coverage."
    missing, inputs = [], {}
    d = svc.REF[(svc.REF.city == c)]
    dl = d[d.locality == loc]
    if len(dl) >= 15:
        ratio = float(dl.price_per_sqft.median() / d.price_per_sqft.median())
        inputs["affordability"] = {"score": round(_lin(ratio, 0.7, 1.5)), "detail": f"locality median is {ratio:.2f}x the city median (asking prices)"}
    else:
        missing.append("affordability (fewer than 15 listings in this locality)")
    inputs["data_coverage"] = {"score": round(min(len(dl), 50) / 50 * 100), "detail": f"{len(dl)} listings in this locality"}
    if lat is None:
        missing += ["transit", "schools", "hospitals", "parks (no coordinates)"]
    else:
        am = await run_in_threadpool(amenities_for, lat, lon, 2.0)
        if not am["available"]:
            missing += ["transit", "schools", "hospitals", "parks (live places unavailable)"]
        else:
            n, near = am["counts"], am["nearest_km"]
            if near["transit"] is not None:
                inputs["transit"] = {"score": round(_lin(near["transit"], 0.3, 2.0)), "detail": f"nearest station/stop {near['transit']} km"}
            else:
                missing.append("transit (none mapped within 2 km)")
            inputs["schools"] = {"score": round(min(n["schools"], 5) / 5 * 100), "detail": f"{n['schools']} mapped within 2 km"}
            inputs["hospitals"] = {"score": round(min(n["hospitals"], 3) / 3 * 100), "detail": f"{n['hospitals']} mapped within 2 km"}
            inputs["parks"] = {"score": round(min(n["parks"], 3) / 3 * 100), "detail": f"{n['parks']} mapped within 2 km"}
    complete = not missing and len(inputs) == 6
    return {"city": c, "locality": loc, "score": round(float(np.mean([v["score"] for v in inputs.values()]))) if complete else None,
            "inputs": inputs, "missing_inputs": missing, "formula": formula, "coordinates_from": src,
            "note": "No score is shown unless every input is available. Amenity data is from OpenStreetMap and may be incomplete."}
