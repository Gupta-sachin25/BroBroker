"""Valuation + market-data endpoints (legacy BrokerZero API, now under /api) + model/monitoring endpoints."""
from __future__ import annotations

import io
import json
import logging
from datetime import datetime, timezone
from typing import Optional

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response

from lib.db import db
from lib.rate_limit import RateLimiter
from ml import config as C
from ml.monitoring import drift_report
from models.valuation import InvestIn, PredictIn
from services import market
from services.hpi import get_hpi_service
from services.valuation import ValuationError, get_valuation_service

log = logging.getLogger("routers.valuation")
router = APIRouter(tags=["valuation"])
_predict_limit = RateLimiter(max_requests=120, window_seconds=60)


def svc():
    return get_valuation_service()


def _city(city: str) -> str:
    try:
        return svc().resolve_city(city)
    except ValuationError as e:
        raise HTTPException(422, str(e))


@router.get("/health")
async def health():
    s = await run_in_threadpool(svc)
    return {"ok": True, "reference_listings": int(len(s.REF)), "model_version": s.version}


@router.get("/cities")
async def cities():
    vc = svc().REF.city.value_counts()
    return [{"city": c, "listings": int(n)} for c, n in vc.items()]


@router.get("/localities")
async def localities(city: str, min_listings: int = Query(5, ge=1)):
    return market.localities(svc(), _city(city), min_listings)


@router.get("/price-trend")
async def price_trend(city: str, locality: Optional[str] = None):
    return market.price_trend(svc(), _city(city))


async def _log_prediction(p: dict, res: dict):
    try:
        await db.prediction_logs.insert_one({
            "ts": datetime.now(timezone.utc), "city": res["locality_context"]["city"], "locality": res["locality_context"]["locality"],
            "sqft": p["sqft"], "logsqft": float(np.log(p["sqft"])), "bhk": p["bhk"], "tier": res["reliability"].get("coverage_tier"),
            "reliability": res["confidence"], "fair_price": res["fair_price"], "model_version": res["model_version"]})
    except Exception as exc:  # monitoring must never break predictions
        log.warning("prediction log failed: %s", exc)


@router.post("/predict", dependencies=[Depends(_predict_limit)])
async def predict(p: PredictIn):
    d = p.model_dump()
    try:
        res = await run_in_threadpool(svc().predict, d)
    except ValuationError as e:
        raise HTTPException(422, str(e))
    res["city_price_index"] = get_hpi_service().summary(res["locality_context"]["city"])
    await _log_prediction(d, res)
    return res


@router.get("/meta")
async def meta():
    s = svc()
    return {"coverage": {"cities": int(s.REF.city.nunique()), "localities": int(s.REF.groupby(["city", "locality"]).ngroups), "listings": int(len(s.REF))},
            "price_type": "Asking prices from listings. Not registered transactions, not an official valuation.",
            "data_dates": "Listing files carry no dates (historical snapshot).",
            "model": {k: v for k, v in s.card.items() if k not in ("features",)}, "model_version": s.version, "sources": s.sources,
            "official_city_index": {k: get_hpi_service().meta.get(k) for k in ["publisher", "compiled_by", "fetched_at", "first_quarter", "last_quarter", "cities"]}}


@router.get("/search")
async def search(q: str, limit: int = Query(10, ge=1, le=50)):
    return market.search(svc(), q, limit)


@router.get("/comparables")
async def comparables(city: str, locality: str, sqft: float = Query(gt=100, lt=20000), bhk: int = Query(ge=1, le=10),
                      latitude: Optional[float] = None, longitude: Optional[float] = None, n: int = Query(6, ge=1, le=30)):
    return await run_in_threadpool(market.comparables, svc(), _city(city), locality, sqft, bhk, latitude, longitude, n)


@router.get("/distribution")
async def distribution(city: str, locality: Optional[str] = None, bins: int = Query(10, ge=3, le=50)):
    return market.distribution(svc(), _city(city), locality, bins)


@router.get("/property-types")
async def property_types(city: str, locality: Optional[str] = None):
    return market.property_types(svc(), _city(city), locality)


@router.get("/facts")
async def facts(city: str, locality: Optional[str] = None):
    return market.facts(svc(), _city(city), locality)


@router.get("/price-history")
async def price_history(city: str, locality: Optional[str] = None):
    """Official RBI city House Price Index (base 2022-23 = 100). City level only: RBI publishes no locality series,
    and the listing data has no dates, so no locality or rupee-per-sqft history is derived (that would be invented)."""
    city = _city(city)
    h = get_hpi_service()
    s = h.series(city)
    if s is None:
        raise HTTPException(404, h.summary(city)["reason"])
    summ = h.summary(city)
    return {"city": city, "hpi_city": summ["hpi_city"], "base": summ["base"], "data_type": summ["data_type"],
            "city_index": [{"quarter": r.quarter, "quarter_start": r.quarter_start.date().isoformat(), "index": float(r["index"])} for _, r in s.iterrows()],
            "latest_quarter": summ["latest_quarter"], "latest_index": summ["latest_index"], "yoy_change_pct": summ["yoy_change_pct"],
            "change_since_2022_23_pct": summ["change_since_2022_23_pct"],
            "scope": "city" + (" (no locality-level official series exists; locality ignored)" if locality else ""),
            "source": h.meta.get("publisher"), "compiled_by": h.meta.get("compiled_by"), "fetched_at": h.meta.get("fetched_at"),
            "note": summ["note"]}


@router.post("/invest")
async def invest(i: InvestIn):
    """Pure calculator: every number comes from the user's assumptions, not market data."""
    loan = i.price * (1 - i.down_payment_pct / 100)
    r, n = i.loan_rate_pct / 1200, i.tenure_years * 12
    emi = loan / n if r == 0 else loan * r * (1 + r) ** n / ((1 + r) ** n - 1)
    upfront = i.price * i.down_payment_pct / 100 + i.price * (i.stamp_duty_pct + i.registration_pct) / 100 + i.other_upfront
    holding_yr = i.price * i.annual_maintenance_pct / 100 + i.annual_property_tax
    out = {"loan_amount": round(loan), "emi_per_month": round(emi), "total_interest": round(emi * n - loan), "upfront_cost": round(upfront),
           "holding_cost_per_year": round(holding_yr), "required_annual_rent_for_target_gross_yield": round(i.price * i.target_gross_yield_pct / 100)}
    if i.monthly_rent:
        ar = i.monthly_rent * 12
        out["gross_yield_pct"] = round(ar / i.price * 100, 2)
        out["net_yield_pct"] = round((ar - holding_yr) / i.price * 100, 2)
    sc = {}
    for name, a in [("conservative", i.appreciation_conservative_pct), ("base", i.appreciation_base_pct), ("optimistic", i.appreciation_optimistic_pct)]:
        fut = i.price * (1 + a / 100) ** i.horizon_years
        rent_total = (i.monthly_rent or 0) * 12 * i.horizon_years
        cost = upfront - i.price * i.down_payment_pct / 100 + holding_yr * i.horizon_years
        gain = fut - i.price + rent_total - cost
        sc[name] = {"assumed_appreciation_pct_per_year": a, "value_after_horizon": round(fut), "net_gain_before_loan_interest": round(gain),
                    "roi_on_price_pct": round(gain / i.price * 100, 1)}
    out["scenarios"] = sc
    out["note"] = "Scenarios use YOUR assumptions, not forecasts. Loan interest, taxes and selling costs are not included in the scenario gain except as stated."
    return out


def _pdf(p: PredictIn) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    s = svc()
    res = s.predict(p.model_dump())
    city = res["locality_context"]["city"]
    cm = market.comparables(s, city, p.locality, p.sqft, p.bhk, p.latitude, p.longitude, 6)
    ds = market.distribution(s, city, p.locality)
    inr = lambda x: f"Rs {x / 1e5:,.1f} lakh" if x < 1e7 else f"Rs {x / 1e7:,.2f} crore"
    st = getSampleStyleSheet()
    H = ParagraphStyle("h", parent=st["Heading2"], textColor=colors.HexColor("#0B1B3A"))
    N, small = st["BodyText"], ParagraphStyle("s", parent=st["BodyText"], fontSize=8, textColor=colors.HexColor("#4B5565"))
    grid = [("FONTSIZE", (0, 0), (-1, -1), 8.5), ("GRID", (0, 0), (-1, -1), .4, colors.HexColor("#C9D1DE")), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF9"))]
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm, title="BroBroker estimate")
    rel = res["reliability"]
    S = [Paragraph("BroBroker: property estimate report", st["Title"]),
         Paragraph(f"{p.locality.title()}, {city} | {p.bhk} BHK | {p.sqft:,.0f} sq ft | Generated {res['valuation_date']} | Model {res['model_version']}", N), Spacer(1, 6),
         Paragraph("Model estimate (not an official valuation or a guaranteed sale price)", H)]
    t = Table([["Estimated fair value", "80% range", "Unit rate", "Reliability"],
               [inr(res["fair_price"]), f"{inr(res['fair_range'][0])} to {inr(res['fair_range'][1])}", f"Rs {res['price_per_sqft']:,} / sq ft", rel["label"]]],
              colWidths=[40 * mm, 60 * mm, 38 * mm, 30 * mm])
    t.setStyle(TableStyle(grid))
    S += [t, Spacer(1, 6), Paragraph(f"Asking price {inr(p.asking_price)} is {res['market_position'].lower()} versus the estimate. Verdict: <b>{res['verdict']}</b>.", N)]
    S += [Paragraph(x.replace("₹", "Rs "), N) for x in res["reasons"]]
    S += [Paragraph(f"Reliability: {rel['basis']} Typical error for this data coverage: about {rel['typical_error_pct']}% (held-out test).", small)]
    if res["main_factors"]:
        S += [Paragraph("Main factors in this estimate", H)]
        rows = [["Factor", "Effect on estimate"]] + [[f["factor"], f"{f['effect_pct']:+.1f}%"] for f in res["main_factors"]]
        t = Table(rows, colWidths=[90 * mm, 60 * mm])
        t.setStyle(TableStyle(grid))
        S += [t]
    b = res["breakdown"]
    rows = [["Step", "Value"], ["Base model price", inr(b["base_model_price"])]] + [[a["factor"] + " (assumption)", f"{a['pct']:+.1f}%"] for a in b["adjustments"]] + [["Final fair value", inr(b["final_fair_price"])]]
    t = Table(rows, colWidths=[90 * mm, 60 * mm])
    t.setStyle(TableStyle(grid))
    S += [Paragraph("How the estimate was built", H), t]
    S += [Paragraph(f"Comparable listings ({cm['count_candidates']} candidates; asking prices)", H)]
    rows = [["Locality", "Area", "BHK", "Price", "Rs/sq ft", "Why similar"]] + [[c["locality"].title()[:22], f"{c['sqft']:.0f}", c["bhk"], inr(c["price"]), f"{c['price_per_sqft']:,.0f}", Paragraph(c["why_similar"], small)] for c in cm["comparables"]]
    t = Table(rows, colWidths=[30 * mm, 15 * mm, 10 * mm, 28 * mm, 20 * mm, 71 * mm])
    t.setStyle(TableStyle(grid + [("VALIGN", (0, 0), (-1, -1), "TOP")]))
    S += [t]
    if ds.get("records"):
        S += [Paragraph(f"Price distribution: {ds['scope']}, {ds['records']} listings, median Rs {ds['median']:,.0f} / sq ft (25th to 75th percentile: Rs {ds['p25']:,.0f} to Rs {ds['p75']:,.0f}).", N)]
    S += [Paragraph("Limits", H)] + [Paragraph(x, small) for x in res["limitations"]]
    doc.build(S)
    return buf.getvalue()


@router.post("/report")
async def report(p: PredictIn):
    try:
        pdf = await run_in_threadpool(_pdf, p)
    except ValuationError as e:
        raise HTTPException(422, str(e))
    return Response(content=pdf, media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="BroBroker_report.pdf"'})


# ------------------------------------------------------------------ model information & monitoring
def _read_json(path):
    if not path.exists():
        raise HTTPException(404, f"{path.name} not generated yet; run the training / evaluation scripts")
    return json.loads(path.read_text())


@router.get("/models/current", tags=["models"])
async def model_current():
    s = svc()
    return {"version": s.version, "kind": s.kind, "card": {k: v for k, v in s.card.items() if k != "features"}, "features": s.card.get("features")}


@router.get("/models/registry", tags=["models"])
async def model_registry():
    return _read_json(C.MODEL_REGISTRY)


@router.get("/models/evaluation", tags=["models"])
async def model_evaluation():
    return _read_json(C.REPORTS_DIR / "evaluation_report_v3.json")


@router.get("/models/data-quality", tags=["models"])
async def data_quality():
    return {"report": _read_json(C.REPORTS_DIR / "data_quality_report.json"), "datasets": _read_json(C.DATASET_REGISTRY)}


@router.get("/models/drift", tags=["models"])
async def model_drift(limit: int = Query(5000, ge=1, le=50000)):
    rows = await db.prediction_logs.find({}, {"_id": 0}).sort("ts", -1).to_list(limit)
    return drift_report(svc().train_profile, rows)
