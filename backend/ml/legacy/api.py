"""BrokerZero price API.
Run:  pip install fastapi uvicorn scikit-learn pandas numpy joblib
      uvicorn api:app --host 0.0.0.0 --port 8000
Needs brokerzero_final_model_v2.joblib and brokerzero_improved_v2.csv in the same folder.
All adjustment percentages below are ASSUMPTIONS (market norms), not learned from data."""
import os, math, warnings
import numpy as np, pandas as pd, joblib
from typing import Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from nbr import multi_nbr, hav as _hav
warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
BUNDLE = joblib.load(os.path.join(HERE, "brokerzero_final_model_v2.joblib"))
MODEL, FEATURES = BUNDLE["model"], BUNDLE["features"]
FAIR_LOW, FAIR_HIGH = BUNDLE["fair_low"], BUNDLE["fair_high"]

DF = pd.read_csv(os.path.join(HERE, "brokerzero_improved_v2.csv"))
REF = DF[DF.source == "B_challenge"].reset_index(drop=True)          # listings with real coordinates
CITY_CENTER = REF.groupby("city")[["latitude", "longitude"]].median()
LOC_CENTER = REF.groupby(["city", "locality"])[["latitude", "longitude"]].median()
LOC_COUNT = REF.groupby(["city", "locality"]).size()
CITY_MODEL = DF.drop_duplicates("city").set_index("city").city_model.to_dict()
LOC_KEYS = set(DF.locality_model.unique())
R = 6371.0

# ---- Adjustment assumptions (editable) ----
ADJ = {
    "ground_floor": -0.03, "top_floor": -0.015, "high_floor_max": 0.03,
    "per_open_side_above_2": 0.012, "hospital_max": 0.025, "hospital_decay_km": 1.2,
    "park_max": 0.03, "park_decay_km": 0.9, "planned_decay_km": 2.0,
    "planned": {"None": 0.0, "Hospital": 0.03, "Park": 0.025, "Metro": 0.06},
}


class PredictIn(BaseModel):
    city: str
    locality: str
    sqft: float = Field(gt=100, lt=20000)
    bhk: int = Field(ge=1, le=10)
    asking_price: float = Field(gt=0, description="INR")
    budget: Optional[float] = Field(None, description="INR; buyer's maximum")
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    resale: int = 1
    under_construction: int = 0
    rera: int = 0
    posted_by: str = "Owner"
    floor: Optional[int] = None
    total_floors: Optional[int] = None
    open_sides: Optional[int] = Field(None, ge=1, le=4)
    nearest_hospital_km: Optional[float] = None
    nearest_park_km: Optional[float] = None
    planned_development: str = "None"          # None | Hospital | Park | Metro
    planned_distance_km: Optional[float] = None


def hav(lat1, lon1, lat2, lon2):
    p = math.pi / 180
    a = math.sin((lat2 - lat1) * p / 2) ** 2 + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def resolve_coords(p: PredictIn):
    if p.latitude is not None and p.longitude is not None:
        return p.latitude, p.longitude, "user_pin"
    key = (p.city, p.locality.strip().lower())
    if key in LOC_CENTER.index:
        r = LOC_CENTER.loc[key]; return float(r.latitude), float(r.longitude), "locality_centroid"
    if p.city in CITY_CENTER.index:
        r = CITY_CENTER.loc[p.city]; return float(r.latitude), float(r.longitude), "city_centre"
    raise HTTPException(422, f"Unknown city '{p.city}'. Use /cities.")


def adjustments(p: PredictIn):
    out, mult = [], 1.0
    def add(label, pct):
        nonlocal mult
        if abs(pct) >= 0.0005:
            out.append({"factor": label, "pct": round(pct * 100, 1)}); mult *= 1 + pct
    if p.floor is not None and p.total_floors:
        rel = p.floor / max(p.total_floors, 1)
        if p.floor == 0: add("Ground floor", ADJ["ground_floor"])
        elif p.floor >= p.total_floors: add("Top floor", ADJ["top_floor"])
        elif p.total_floors >= 10 and rel > 0.5: add("High floor", ADJ["high_floor_max"] * rel)
    if p.open_sides is not None:
        add(f"{p.open_sides} open sides", ADJ["per_open_side_above_2"] * (p.open_sides - 2))
    if p.nearest_hospital_km is not None:
        add("Hospital nearby", ADJ["hospital_max"] * math.exp(-p.nearest_hospital_km / ADJ["hospital_decay_km"]))
    if p.nearest_park_km is not None:
        add("Park nearby", ADJ["park_max"] * math.exp(-p.nearest_park_km / ADJ["park_decay_km"]))
    return out, mult


def planned_upside(p: PredictIn):
    base = ADJ["planned"].get(p.planned_development, 0.0)
    if base == 0 or p.planned_distance_km is None:
        return 0.0
    return base * math.exp(-p.planned_distance_km / ADJ["planned_decay_km"])


app = FastAPI(title="BrokerZero API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/health")
def health():
    return {"ok": True, "reference_listings": len(REF)}


@app.get("/cities")
def cities():
    vc = REF.city.value_counts()
    return [{"city": c, "listings": int(n)} for c, n in vc.items()]


@app.get("/localities")
def localities(city: str, min_listings: int = 5):
    s = LOC_COUNT[LOC_COUNT.index.get_level_values(0) == city]
    s = s[s >= min_listings].sort_values(ascending=False)
    return [{"locality": k[1], "listings": int(n)} for k, n in s.items()]


@app.get("/price-trend")
def price_trend(city: str, locality: Optional[str] = None):
    """Median price per sqft in the dataset. The data has no dates, so this is a snapshot, NOT a time series."""
    d = REF[REF.city == city]
    out = {"city_median_ppsf": float(d.price_per_sqft.median()) if len(d) else None, "nearby_localities": []}
    top = d.groupby("locality").price_per_sqft.agg(["median", "count"]).query("count >= 15").sort_values("count", ascending=False).head(8)
    out["nearby_localities"] = [{"locality": i, "median_ppsf": float(r["median"]), "listings": int(r["count"])} for i, r in top.iterrows()]
    return out


@app.post("/predict")
def predict(p: PredictIn):
    lat, lon, coords_src = resolve_coords(p)
    city_c = CITY_CENTER.loc[p.city] if p.city in CITY_CENTER.index else None
    dcen = hav(lat, lon, city_c.latitude, city_c.longitude) if city_c is not None else np.nan
    loc = p.locality.strip().lower()
    lkey = f"{p.city}|{loc}"
    q = pd.DataFrame([{"locality_key": lkey, "bhk": p.bhk, "sqft": p.sqft, "latitude": lat, "longitude": lon}])
    nb = multi_nbr(q, REF)                       # neighbours never come from the same locality
    row = {"city_model": CITY_MODEL.get(p.city, "Other cities"), "posted_by": p.posted_by,
           "locality_model": lkey if lkey in LOC_KEYS else f"{p.city}|other", "sqft": p.sqft, "logsqft": math.log(p.sqft),
           "bhk": p.bhk, "resale": p.resale, "under_construction": p.under_construction,
           "ready_to_move": 0 if p.under_construction else 1, "rera": p.rera,
           "latitude": lat, "longitude": lon, "dist_center_km": dcen}
    X = pd.concat([pd.DataFrame([row]), nb.reset_index(drop=True)], axis=1)[FEATURES]
    base = float(np.exp(MODEL.predict(X))[0])

    adj_list, mult = adjustments(p)
    fair = base * mult
    low, high = fair * FAIR_LOW, fair * FAIR_HIGH
    upside_pct = planned_upside(p)

    n_loc = int(LOC_COUNT.get((p.city, loc), 0))
    if coords_src == "user_pin" and n_loc >= 50: conf = "High"
    elif n_loc >= 15 and coords_src != "city_centre": conf = "Medium"
    else: conf = "Low"

    ask = p.asking_price; ratio = ask / fair
    budget = p.budget
    reasons = [f"Asking price is {abs(ratio - 1) * 100:.0f}% {'above' if ratio > 1 else 'below'} our estimated fair price (₹{fair / 1e5:.1f} lakh)."]
    if budget and ask > budget * 1.10:
        verdict = "Walk away"; reasons.append("Asking price is more than 10% over your budget.")
    elif ratio <= 1.05:
        verdict = "Buy" if not budget or ask <= budget else "Negotiate"
        reasons.append("Price is within or below the fair range.")
        if budget and ask > budget: reasons.append("It is slightly over your budget, so negotiate it down.")
    elif ratio <= 1.30:
        verdict = "Negotiate"; reasons.append("Price is above the fair estimate, so there is room to negotiate.")
    else:
        verdict = "Walk away"; reasons.append("Price is far above the fair estimate; better value is likely elsewhere.")
    if conf == "Low": reasons.append("Confidence is low: few similar listings in this area. Treat this as a rough guide.")
    if upside_pct > 0: reasons.append(f"A planned {p.planned_development.lower()} nearby could add about {upside_pct * 100:.1f}% over time (not included in the fair price).")

    walk_away = min(budget, fair * 1.10) if budget else fair * 1.10
    return {
        "verdict": verdict, "reasons": reasons, "confidence": conf,
        "data_quality": {"Good": "Good", "High": "Good", "Medium": "Fair", "Low": "Limited"}.get(conf, "Limited"),
        "market_position": "Below market" if ratio < 0.95 else ("Fair" if ratio <= 1.05 else "Above market"),
        "valuation_date": __import__("datetime").date.today().isoformat(),
        "comparable_records_in_locality": n_loc,
        "fair_price": round(fair, -3), "fair_range": [round(low, -3), round(high, -3)],
        "price_per_sqft": round(fair / p.sqft),
        "breakdown": {"base_model_price": round(base, -3), "adjustments": adj_list, "final_fair_price": round(fair, -3),
                      "possible_future_upside_pct": round(upside_pct * 100, 1)},
        "negotiation": {"opening_offer": round(min(ask, fair * 0.88), -3), "target_price": round(min(ask, fair), -3),
                        "walk_away_price": round(walk_away, -3), "possible_saving": round(max(ask - fair, 0), -3)},
        "data_notes": {"coordinates_from": coords_src, "listings_in_locality": n_loc,
                       "disclaimer": "Estimate from public listing data (asking prices), not a valuation. Verify title, RERA and legal status."},
    }

# ---- Price history (needs a city HPI file you download; see city_hpi_TEMPLATE.csv) ----
HPI_FILE = os.environ.get("HPI_FILE", os.path.join(HERE, "city_hpi.csv"))
ANCHOR_QUARTER = os.environ.get("ANCHOR_QUARTER", "")   # quarter when the listing data was collected, e.g. 2020-Q1
HPI_ALIAS = {"Noida": "Gautam Buddha Nagar", "Bengaluru": "Bangalore", "Delhi NCR": "Delhi"}


@app.get("/price-history")
def price_history(city: str, locality: Optional[str] = None):
    """City series = REAL official index (RBI/NHB) that you supply in city_hpi.csv.
    Locality series = ESTIMATE: locality's median price per sqft today scaled by the city index. The listing data has no dates."""
    if not os.path.exists(HPI_FILE):
        raise HTTPException(404, "city_hpi.csv not found. Download the RBI/NHB city HPI series and save it (see city_hpi_TEMPLATE.csv).")
    h = pd.read_csv(HPI_FILE)
    c = HPI_ALIAS.get(city, city)
    h = h[h.city.str.lower() == c.lower()].sort_values("quarter")
    if h.empty:
        raise HTTPException(404, f"No HPI series for {city}.")
    anchor = ANCHOR_QUARTER if ANCHOR_QUARTER in set(h.quarter) else h.quarter.iloc[-1]
    a_idx = float(h[h.quarter == anchor]["index"].iloc[0])
    d = REF[REF.city == city]
    if locality:
        dl = d[d.locality == locality.strip().lower()]
        base = float(dl.price_per_sqft.median()) if len(dl) >= 5 else float(d.price_per_sqft.median())
        scope = "locality" if len(dl) >= 5 else "city (too few listings in this locality)"
    else:
        base, scope = float(d.price_per_sqft.median()), "city"
    return {
        "city_index": [{"quarter": r.quarter, "index": float(r["index"])} for _, r in h.iterrows()],
        "estimated_ppsf": [{"quarter": r.quarter, "ppsf": round(base * float(r["index"]) / a_idx)} for _, r in h.iterrows()],
        "anchor_quarter": anchor, "scope": scope,
        "note": "City index is official data. The ₹/sq ft line is an ESTIMATE: today's listing median scaled by the city trend, not actual locality sales.",
    }


# =====================  Blueprint features: search, comparables, analytics, calculator, report  =====================
import json as _json, io, datetime as _dt
from fastapi.responses import Response

_CARD = _json.load(open(os.path.join(HERE, "model_card.json"))) if os.path.exists(os.path.join(HERE, "model_card.json")) else {}
_SOURCES = _json.load(open(os.path.join(HERE, "data_sources.json"))) if os.path.exists(os.path.join(HERE, "data_sources.json")) else {}


@app.get("/meta")
def meta():
    """Trust cues: what data this is, how big, how accurate."""
    return {"coverage": {"cities": int(REF.city.nunique()), "localities": int(REF.groupby(["city", "locality"]).ngroups), "listings": int(len(REF))},
            "price_type": "Asking prices from listings. Not registered transactions, not an official valuation.",
            "data_dates": "Listing files carry no dates (historical snapshot).",
            "model": _CARD, "sources": _SOURCES}


@app.get("/search")
def search(q: str, limit: int = 10):
    """Type-ahead over 'locality, city'."""
    ql = q.strip().lower()
    if len(ql) < 2: return []
    g = LOC_COUNT.reset_index(); g.columns = ["city", "locality", "listings"]
    m = g[g.locality.str.contains(ql, regex=False) | g.city.str.lower().str.contains(ql, regex=False)]
    m = m.sort_values("listings", ascending=False).head(limit)
    return [{"label": f"{r.locality.title()}, {r.city}", "city": r.city, "locality": r.locality, "listings": int(r.listings)} for r in m.itertuples()]


def _scope(city, locality, min_n=15):
    d = REF[REF.city == city]
    if locality:
        dl = d[d.locality == locality.strip().lower()]
        if len(dl) >= min_n: return dl, "locality"
        return d, "city (fewer than %d listings in this locality)" % min_n
    return d, "city"


@app.get("/comparables")
def comparables(city: str, locality: str, sqft: float, bhk: int, latitude: Optional[float] = None, longitude: Optional[float] = None, n: int = 6):
    """Similar LISTINGS (asking prices) with a plain-language reason for each match."""
    p = PredictIn(city=city, locality=locality, sqft=sqft, bhk=bhk, asking_price=1)
    lat, lon, src = resolve_coords(p) if latitude is None else (latitude, longitude, "user_pin")
    d = REF[(REF.city == city) & (REF.bhk.between(bhk - 1, bhk + 1))].copy()
    d["km"] = [hav(lat, lon, a, b) for a, b in zip(d.latitude.values, d.longitude.values)]
    d["size_diff"] = (d.sqft - sqft).abs() / sqft
    d = d[(d.size_diff <= 0.35) & (d.km <= 15)]
    d["score"] = d.km + d.size_diff * 10 + (d.bhk != bhk) * 3
    top = d.sort_values("score").head(n)
    out = []
    for r in top.itertuples():
        why = [f"{r.km:.1f} km away"]
        why.append("same BHK" if r.bhk == bhk else f"{int(r.bhk)} BHK (one off)")
        why.append(f"area within {r.size_diff * 100:.0f}% of yours")
        if r.locality == locality.strip().lower(): why.append("same locality")
        out.append({"locality": r.locality, "sqft": float(r.sqft), "bhk": int(r.bhk), "price": float(r.price), "price_per_sqft": float(r.price_per_sqft),
                    "distance_km": round(float(r.km), 2), "resale": int(r.resale), "type": "Listing (asking price)", "why_similar": ", ".join(why)})
    return {"count_candidates": int(len(d)), "comparables": out, "coordinates_from": src,
            "note": "Asking prices from listings, not registered transactions."}


@app.get("/distribution")
def distribution(city: str, locality: Optional[str] = None, bins: int = 10):
    d, scope = _scope(city, locality)
    v = d.price_per_sqft.values
    lo, hi = np.percentile(v, [1, 99]); vv = v[(v >= lo) & (v <= hi)]
    counts, edges = np.histogram(vv, bins=bins)
    q1, med, q3 = np.percentile(v, [25, 50, 75]); iqr = q3 - q1
    return {"scope": scope, "records": int(len(v)), "unit": "INR per sq ft (asking)", "p25": float(q1), "median": float(med), "p75": float(q3),
            "outliers": int(((v < q1 - 1.5 * iqr) | (v > q3 + 1.5 * iqr)).sum()),
            "histogram": [{"from": float(edges[i]), "to": float(edges[i + 1]), "count": int(counts[i])} for i in range(len(counts))],
            "note": "Histogram clips the lowest and highest 1% of prices."}


@app.get("/property-types")
def property_types(city: str, locality: Optional[str] = None):
    """The source data has no flat/plot/villa field, so groups are BHK sizes."""
    d, scope = _scope(city, locality, 30)
    g = d.assign(g=d.bhk.clip(upper=5)).groupby("g").price_per_sqft.agg(["median", "count"]).reset_index()
    return {"scope": scope, "unit": "INR per sq ft (asking)", "note": "Grouped by BHK because the data has no property-type field.",
            "groups": [{"group": (f"{int(r.g)} BHK" if r.g < 5 else "5+ BHK"), "median_ppsf": float(r["median"]), "records": int(r["count"])} for _, r in g.iterrows() if r["count"] >= 5]}


@app.get("/facts")
def facts(city: str, locality: Optional[str] = None):
    """Grounding bundle for the AI assistant: answer ONLY from this JSON."""
    dist = distribution(city, locality); pt = property_types(city, locality)
    return {"scope": dist["scope"], "records": dist["records"], "median_ppsf": dist["median"], "p25_ppsf": dist["p25"], "p75_ppsf": dist["p75"],
            "by_bhk": pt["groups"], "model": _CARD,
            "why_a_range": "The model's typical error on unseen localities is about 21%, so a single number would claim false precision. The range covers 80% of test listings.",
            "price_type": "Asking prices (listings), not registered transactions.", "data_dates": "No dates in the source files.",
            "rules": ["Do not invent amenities, legal status or future appreciation.", "Say when data is missing."]}


class InvestIn(BaseModel):
    price: float = Field(gt=0)
    down_payment_pct: float = 20
    loan_rate_pct: float = 8.5
    tenure_years: int = 20
    stamp_duty_pct: float = 5.0           # assumption: varies by state
    registration_pct: float = 1.0         # assumption: varies by state
    other_upfront: float = 0              # brokerage, legal, interiors...
    monthly_rent: Optional[float] = None
    annual_maintenance_pct: float = 1.0   # of price, assumption
    annual_property_tax: float = 0
    target_gross_yield_pct: float = 3.0
    horizon_years: int = 5
    appreciation_conservative_pct: float = 2.0
    appreciation_base_pct: float = 5.0
    appreciation_optimistic_pct: float = 8.0


@app.post("/invest")
def invest(i: InvestIn):
    """Pure calculator. Every number below comes from the user's assumptions, not from market data."""
    loan = i.price * (1 - i.down_payment_pct / 100); r = i.loan_rate_pct / 1200; n = i.tenure_years * 12
    emi = loan / n if r == 0 else loan * r * (1 + r) ** n / ((1 + r) ** n - 1)
    upfront = i.price * i.down_payment_pct / 100 + i.price * (i.stamp_duty_pct + i.registration_pct) / 100 + i.other_upfront
    holding_yr = i.price * i.annual_maintenance_pct / 100 + i.annual_property_tax
    out = {"loan_amount": round(loan), "emi_per_month": round(emi), "total_interest": round(emi * n - loan), "upfront_cost": round(upfront),
           "holding_cost_per_year": round(holding_yr),
           "required_annual_rent_for_target_gross_yield": round(i.price * i.target_gross_yield_pct / 100)}
    if i.monthly_rent:
        ar = i.monthly_rent * 12
        out["gross_yield_pct"] = round(ar / i.price * 100, 2); out["net_yield_pct"] = round((ar - holding_yr) / i.price * 100, 2)
    sc = {}
    for name, a in [("conservative", i.appreciation_conservative_pct), ("base", i.appreciation_base_pct), ("optimistic", i.appreciation_optimistic_pct)]:
        fut = i.price * (1 + a / 100) ** i.horizon_years
        rent_total = (i.monthly_rent or 0) * 12 * i.horizon_years
        cost = upfront - i.price * i.down_payment_pct / 100 + holding_yr * i.horizon_years   # stamp/reg + other + holding
        gain = fut - i.price + rent_total - cost
        sc[name] = {"assumed_appreciation_pct_per_year": a, "value_after_horizon": round(fut), "net_gain_before_loan_interest": round(gain),
                    "roi_on_price_pct": round(gain / i.price * 100, 1)}
    out["scenarios"] = sc
    out["note"] = "Scenarios use YOUR assumptions, not forecasts. Loan interest, taxes and selling costs are not included in the scenario gain except as stated."
    return out


def _pdf(p: PredictIn):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.graphics.shapes import Drawing
    from reportlab.graphics.charts.barcharts import VerticalBarChart
    res = predict(p); cm = comparables(p.city, p.locality, p.sqft, p.bhk, p.latitude, p.longitude, 6); ds = distribution(p.city, p.locality)
    inr = lambda x: f"Rs {x / 1e5:,.1f} lakh" if x < 1e7 else f"Rs {x / 1e7:,.2f} crore"
    st = getSampleStyleSheet(); H = ParagraphStyle("h", parent=st["Heading2"], textColor=colors.HexColor("#0B1B3A")); N = st["BodyText"]
    small = ParagraphStyle("s", parent=N, fontSize=8, textColor=colors.HexColor("#4B5565"))
    buf = io.BytesIO(); doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm, title="BrokerZero estimate")
    S = [Paragraph("BrokerZero: property estimate report", st["Title"]),
         Paragraph(f"{p.locality.title()}, {p.city} | {p.bhk} BHK | {p.sqft:,.0f} sq ft | Generated {res['valuation_date']}", N), Spacer(1, 6),
         Paragraph("Model estimate (not an official valuation or a guaranteed sale price)", H)]
    t = Table([["Estimated fair value", "Range", "Unit rate", "Data quality"],
               [inr(res["fair_price"]), f"{inr(res['fair_range'][0])} to {inr(res['fair_range'][1])}", f"Rs {res['price_per_sqft']:,} / sq ft", res["data_quality"]]], colWidths=[40 * mm, 60 * mm, 38 * mm, 30 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0B1B3A")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                           ("GRID", (0, 0), (-1, -1), .4, colors.HexColor("#C9D1DE")), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    S += [t, Spacer(1, 6), Paragraph(f"Asking price {inr(p.asking_price)} is {res['market_position'].lower()} versus the estimate. Verdict: <b>{res['verdict']}</b>.", N)]
    S += [Paragraph(x.replace("\u20b9", "Rs "), N) for x in res["reasons"]]
    S += [Paragraph("How the estimate was built", H)]
    b = res["breakdown"]; rows = [["Step", "Value"], ["Base model price", inr(b["base_model_price"])]] + [[a["factor"] + " (assumption)", f"{a['pct']:+.1f}%"] for a in b["adjustments"]] + [["Final fair value", inr(b["final_fair_price"])]]
    t = Table(rows, colWidths=[90 * mm, 60 * mm]); t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 8.5), ("GRID", (0, 0), (-1, -1), .4, colors.HexColor("#C9D1DE")), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF9"))]))
    S += [t, Paragraph("Floor, open-side, hospital and park adjustments are editable assumptions, not learned from the data.", small)]
    S += [Paragraph(f"Comparable listings ({cm['count_candidates']} candidates; asking prices)", H)]
    rows = [["Locality", "Area", "BHK", "Price", "Rs/sq ft", "Why similar"]] + [[c["locality"].title()[:22], f"{c['sqft']:.0f}", c["bhk"], inr(c["price"]), f"{c['price_per_sqft']:,.0f}", Paragraph(c["why_similar"], small)] for c in cm["comparables"]]
    t = Table(rows, colWidths=[30 * mm, 15 * mm, 10 * mm, 28 * mm, 20 * mm, 71 * mm]); t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 8), ("GRID", (0, 0), (-1, -1), .4, colors.HexColor("#C9D1DE")), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF9")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    S += [t, Paragraph(f"Price distribution: {ds['scope']}, {ds['records']} listings, median Rs {ds['median']:,.0f} / sq ft (25th to 75th percentile: Rs {ds['p25']:,.0f} to Rs {ds['p75']:,.0f}).", N)]
    d = Drawing(170 * mm, 55 * mm); ch = VerticalBarChart(); ch.x, ch.y, ch.width, ch.height = 10, 10, 160 * 2.83, 45 * 2.83 * .8
    ch.data = [[h["count"] for h in ds["histogram"]]]; ch.categoryAxis.categoryNames = [f"{h['from'] / 1000:.1f}k" for h in ds["histogram"]]; ch.bars[0].fillColor = colors.HexColor("#2563EB")
    ch.categoryAxis.labels.fontSize = 6; ch.valueAxis.labels.fontSize = 6; d.add(ch); S += [d, Paragraph("Histogram of asking price per sq ft (INR). Lowest and highest 1% clipped.", small)]
    S += [Paragraph("Data, model and limits", H),
          Paragraph(f"Data: asking prices from public Kaggle listing datasets ({_CARD.get('training_rows', 'n/a')} training rows); no registered transactions; the files carry no dates. Model: gradient boosting. On localities it had never seen: typical error {_CARD.get('median_abs_pct_error', 'n/a')}%, R2 {_CARD.get('r2_price', 'n/a')}, MAE about Rs {int(_CARD.get('mae_inr', 0)) / 1e5:,.1f} lakh.", N),
          Paragraph("This report is an estimate from public listing data. It is not an official valuation and does not verify title, RERA status or legal clearance.", small)]
    doc.build(S); return buf.getvalue()


@app.post("/report")
def report(p: PredictIn):
    return Response(content=_pdf(p), media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="BrokerZero_report.pdf"'})
