"""Grounded AI property assistant.

For every user turn the backend RETRIEVES facts first (model valuation, comparables, locality statistics)
and passes them to the LLM as a JSON block. The LLM is instructed to answer only from that block and to
label verified data vs model estimates vs assumptions. Prices always come from the valuation model.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Optional

from services import market
from services.hpi import get_hpi_service
from services.valuation import ValuationError, ValuationService

log = logging.getLogger("services.assistant")

SYSTEM_PROMPT = """You are BroBroker's property assistant for home buyers in India.
You receive a GROUNDING_DATA JSON block with every user message. It is retrieved from the BroBroker backend:
- "valuation": output of BroBroker's price model (a MODEL ESTIMATE with an 80% range and a reliability label)
- "comparables", "locality_stats", "other_localities_mentioned": VERIFIED DATA = asking prices from real listings in the dataset
- "city_price_index": OFFICIAL DATA = RBI House Price Index for the whole city (registered transactions, quarterly). It is the ONLY
  price-trend data available. It is city-level, not locality-level, and is not built into the model estimate.
- "unavailable": things BroBroker has no data for

Rules (strict):
1. Use only numbers that appear in GROUNDING_DATA. Never invent prices, price trends, appreciation, rental yields, amenities,
   nearby facilities, builder reputation, legal or RERA status. If something is not in the data, say plainly that BroBroker does not have it
   and suggest how the buyer can check it (site visit, RERA portal, sub-registrar office, Google Maps, society office).
2. Label every important figure as one of: "Verified listing data", "Model estimate" or "Assumption". Asking prices are not sale prices.
3. For "is it overpriced" compare the asking price with the model's fair price AND range; mention the reliability label and typical error.
4. For negotiation use the valuation's negotiation numbers (opening offer, target, walk-away) and explain why.
5. For investment questions: BroBroker has no rent data and no locality price history. You may describe the city's PAST trend from
   city_price_index (label it "Official RBI city index"), but never project it forward or apply it to the locality. Discuss price level vs the
   city, data coverage, and point the buyer to the investment calculator (their own assumptions).
6. If no property details are available, ask for city, locality, size (sq ft), BHK and asking price.
7. Be practical and concise: short paragraphs or bullet points, Indian number format (lakh / crore), under 250 words unless asked for more.
8. Never present an estimate as a guaranteed market price or an official valuation."""

PROPERTY_FIELDS = ["city", "locality", "sqft", "bhk", "asking_price", "budget", "latitude", "longitude", "resale", "under_construction", "rera", "posted_by",
                   "floor", "total_floors", "open_sides", "nearest_hospital_km", "nearest_park_km", "planned_development", "planned_distance_km"]


def _mentioned_localities(svc: ValuationService, city: str, text: str, own: str | None) -> list[str]:
    t = " " + re.sub(r"[^a-z0-9 ]", " ", text.lower()) + " "
    locs = [l for l in svc.LOC_COUNT.loc[city].index if len(l) >= 5 and f" {l} " in t and l != own] if city in svc.LOC_COUNT.index.get_level_values(0) else []
    return sorted(locs, key=len, reverse=True)[:3]


def build_grounding(svc: ValuationService, prop: dict, user_text: str) -> dict:
    g: dict = {"unavailable": ["nearby facilities / amenities (no reliable amenity data in BroBroker)", "locality-level price history and future appreciation forecasts",
                               "rental data", "registered sale prices", "legal, title and RERA verification", "builder reputation"]}
    city_in, loc_in = prop.get("city"), prop.get("locality")
    if not city_in:
        g["note"] = "No property details provided yet."
        return g
    try:
        city = svc.resolve_city(city_in)
    except ValuationError as e:
        g["error"] = str(e)
        return g
    g["city"] = city
    g["city_price_index"] = get_hpi_service().summary(city)
    if all(prop.get(k) for k in ["locality", "sqft", "bhk"]):
        p = {k: prop.get(k) for k in PROPERTY_FIELDS if prop.get(k) is not None}
        p["city"] = city
        try:
            if p.get("asking_price"):
                v = svc.predict(p)
                g["valuation"] = {k: v[k] for k in ["verdict", "verdict_if_assumptions_hold", "reasons", "model_estimate", "model_range", "adjusted_estimate", "fair_price", "fair_range", "price_per_sqft", "market_position", "negotiation",
                                                    "reliability", "comparable_basis", "main_factors", "breakdown", "limitations", "warnings", "model_version"]}
                g["valuation"]["asking_price"] = p["asking_price"]
                g["valuation"]["asking_price_per_sqft"] = round(p["asking_price"] / p["sqft"])
            else:
                e = svc.estimate(p)
                fair = e["base_price"]
                g["valuation"] = {"fair_price": round(fair, -3), "fair_range": [round(fair * e["low_ratio"], -3), round(fair * e["high_ratio"], -3)],
                                  "price_per_sqft": round(fair / p["sqft"]), "reliability": e["reliability"], "main_factors": e["factors"],
                                  "note": "No asking price given, so no verdict or negotiation numbers."}
            cm = market.comparables(svc, city, p["locality"], float(p["sqft"]), int(p["bhk"]), p.get("latitude"), p.get("longitude"), 5)
            g["comparables"] = cm["comparables"]
        except ValuationError as e:
            g["error"] = str(e)
    if loc_in:
        f = market.facts(svc, city, loc_in)
        g["locality_stats"] = {k: f[k] for k in ["scope", "records", "median_ppsf", "p25_ppsf", "p75_ppsf", "by_bhk", "by_status"]}
        g["locality_stats"]["city_median_ppsf"] = market.price_trend(svc, city)["city_median_ppsf"]
    others = _mentioned_localities(svc, city, user_text, (loc_in or "").lower())
    if others:
        g["other_localities_mentioned"] = []
        for o in others:
            d = market.distribution(svc, city, o)
            g["other_localities_mentioned"].append({"locality": o, "scope": d["scope"], "records": d["records"], "median_ppsf": d.get("median")})
    g["data_type"] = "Asking prices from public listings (no dates, not registered transactions)."
    return g


def compose_user_turn(user_text: str, grounding: dict) -> str:
    return f"{user_text}\n\nGROUNDING_DATA:\n```json\n{json.dumps(grounding, default=str)}\n```"


def _grounded_numbers(obj) -> list[float]:
    nums: list[float] = []
    if isinstance(obj, bool):
        return nums
    if isinstance(obj, (int, float)):
        nums.append(float(obj))
    elif isinstance(obj, dict):
        for v in obj.values():
            nums.extend(_grounded_numbers(v))
    elif isinstance(obj, list):
        for v in obj:
            nums.extend(_grounded_numbers(v))
    return nums


_PRICE_RE = re.compile(
    r"(?:₹|Rs\.?)\s*([\d,]+(?:\.\d+)?)\s*(crore|cr|lakh|lac|k)?\b"
    r"|([\d,]+(?:\.\d+)?)\s*(crore|cr|lakh|lac)\b",
    re.IGNORECASE,
)


def verify_reply_grounding(reply: str, grounding: dict) -> str:
    """Post-generation guardrail: flag any currency figure in an LLM reply that is not backed by GROUNDING_DATA."""
    allowed = [n for n in _grounded_numbers(grounding) if n > 0]
    if not allowed or not reply:
        return reply
    mults = {"crore": 1e7, "cr": 1e7, "lakh": 1e5, "lac": 1e5, "k": 1e3}
    for m in _PRICE_RE.finditer(reply):
        raw_num = m.group(1) or m.group(3)
        unit = (m.group(2) or m.group(4) or "").lower()
        try:
            val = float(raw_num.replace(",", "")) * mults.get(unit, 1.0)
        except ValueError:
            continue
        if not any(abs(val - a) <= max(1000.0, 0.03 * a) for a in allowed):
            log.warning("assistant reply contained ungrounded price figure: %s", m.group(0))
            return reply + "\n\nNote: Please verify any figures above against BroBroker's Model estimate and Comparable listings."
    return reply


def data_only_reply(grounding: dict) -> str:
    """Answer built only from retrieved backend data. Used when no LLM is configured or reachable."""
    inr = lambda x: f"₹{x / 1e7:.2f} crore" if x >= 1e7 else f"₹{x / 1e5:.1f} lakh"
    v = grounding.get("valuation")
    if not v:
        return grounding.get("error") or "Please share the city, locality, size (sq ft), BHK and asking price so I can use BroBroker's price model. I only answer from BroBroker's data."
    lo, hi = (v.get("model_range") or v["fair_range"])
    est = v.get("model_estimate", v["fair_price"])
    rel = v["reliability"]
    lines = [f"Model estimate (not a sale price): {inr(est)}, 80% range {inr(lo)} to {inr(hi)}.",
             f"Reliability: {rel['label']}. {rel['basis']} Typical error about {rel['typical_error_pct']}%."]
    if v.get("verdict"):
        lines.append(f"Verdict: {v['verdict']}. " + " ".join(v.get("reasons", [])[:2]))
        n = v.get("negotiation") or {}
        if n:
            lines.append(f"Negotiation numbers (from the model estimate): open near {inr(n['opening_offer'])}, target {inr(n['target_price'])}, walk away above {inr(n['walk_away_price'])}.")
    ls = grounding.get("locality_stats")
    if ls and ls.get("median_ppsf"):
        lines.append(f"Verified listing data: median asking price in {ls['scope']} is ₹{ls['median_ppsf']:,.0f} per sq ft ({ls['records']} listings).")
    lines.append("I don't have nearby facilities, rent, locality price history or legal/RERA status. Check those on site, on the state RERA portal and with a lawyer. (AI chat is offline, so this is a data-only answer.)")
    return "\n".join(lines)
