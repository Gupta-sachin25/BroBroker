"""Reusable, reproducible cleaning pipeline for BrokerZero listing data.

Usage:  cd /app/backend && python -m ml.data_pipeline [--raw path.csv]

Every step is recorded (counts in / out) in reports/data_quality_report.json and the
dataset is versioned (sha256 of input + output) in data/dataset_registry.json.
Records are NEVER fabricated: rows are standardised, flagged or excluded, nothing is invented.
Coordinates that are clearly wrong are replaced only by the median of the SAME locality's
valid coordinates (flagged as `locality_imputed`), otherwise left missing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from ml import config as C

log = logging.getLogger("ml.data_pipeline")

REQUIRED_COLUMNS = {
    "listing_id": "object", "source": "object", "city": "object", "locality": "object",
    "price": "float", "sqft": "float", "bhk": "int",
}
OPTIONAL_COLUMNS = ["posted_by", "under_construction", "rera", "ready_to_move", "resale", "latitude", "longitude"]

PRICE_TYPE_BY_SOURCE = {
    "B_challenge": "asking_price",   # Kaggle 'House Price Prediction Challenge' train.csv: listing asking prices
    "A_metro": "asking_price",       # Kaggle 'Housing Prices in Metropolitan Areas of India': listing asking prices
}


# ----------------------------------------------------------------------------- helpers
def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def haversine_km(lat1, lon1, lat2, lon2):
    p = np.pi / 180
    a = np.sin((lat2 - lat1) * p / 2) ** 2 + np.cos(lat1 * p) * np.cos(lat2 * p) * np.sin((lon2 - lon1) * p / 2) ** 2
    return 2 * C.EARTH_R_KM * np.arcsin(np.sqrt(a))


_CITY_ALIASES = {
    "bengaluru": "Bangalore", "bangalore": "Bangalore", "gurugram": "Gurgaon", "gurgaon": "Gurgaon",
    "new delhi": "Delhi", "delhi": "Delhi", "bombay": "Mumbai", "mumbai": "Mumbai", "madras": "Chennai",
    "calcutta": "Kolkata", "kolkata": "Kolkata", "poona": "Pune", "greater noida": "Greater Noida",
}


def normalize_city(name: str) -> str:
    s = re.sub(r"\s+", " ", str(name or "").strip())
    return _CITY_ALIASES.get(s.lower(), s)


def normalize_locality(name: str, city: str | None = None) -> str:
    """Deterministic locality standardisation: case, brackets, dashes, dots, 'sec' -> 'sector', trailing city."""
    s = str(name or "").lower().strip()
    s = s.replace("&", " and ")
    s = re.sub(r"[()\[\]{}]", " ", s)
    s = re.sub(r"[.,;:/\\'\"`]", " ", s)
    s = re.sub(r"[-_]+", " ", s)
    s = re.sub(r"\bsec\b", "sector", s)
    s = re.sub(r"\bph\b", "phase", s)
    s = re.sub(r"\bstg\b", "stage", s)
    s = re.sub(r"\bw\b", "west", s)
    s = re.sub(r"\be\b", "east", s)
    s = re.sub(r"\s+", " ", s).strip()
    if city:
        c = city.lower()
        if s.endswith(" " + c) and len(s) > len(c) + 2:
            s = s[: -len(c) - 1].strip()
    return s


def robust_z(x: pd.Series) -> pd.Series:
    med = x.median()
    mad = (x - med).abs().median() * 1.4826
    if not np.isfinite(mad) or mad < 1e-6:
        return pd.Series(0.0, index=x.index)
    return (x - med) / mad


# ----------------------------------------------------------------------------- validation
def validate_schema(df: pd.DataFrame) -> list[str]:
    """Validate an incoming dataset. Returns a list of problems (empty = OK)."""
    problems = []
    for col in REQUIRED_COLUMNS:
        if col not in df.columns:
            problems.append(f"missing required column '{col}'")
    if problems:
        return problems
    for col in ["price", "sqft", "bhk"]:
        bad = pd.to_numeric(df[col], errors="coerce").isna().sum()
        if bad:
            problems.append(f"{bad} rows have non-numeric '{col}'")
    unknown_src = set(df["source"].dropna().unique()) - set(PRICE_TYPE_BY_SOURCE)
    if unknown_src:
        problems.append(f"unknown source(s) {sorted(unknown_src)}: add them to PRICE_TYPE_BY_SOURCE with their price type before mixing")
    if "is_synthetic" in df.columns and (df["is_synthetic"].fillna(0) != 0).any():
        problems.append("dataset contains synthetic rows (is_synthetic != 0); synthetic data must not be used for training or accuracy claims")
    return problems


# ----------------------------------------------------------------------------- main pipeline
def clean(df_raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    steps: list[dict] = []

    def step(name, before, after, detail=""):
        steps.append({"step": name, "rows_before": int(before), "rows_after": int(after), "detail": detail})

    df = df_raw.copy()
    n0 = len(df)
    problems = validate_schema(df)
    if problems:
        raise ValueError("Dataset failed validation: " + "; ".join(problems))
    for c in OPTIONAL_COLUMNS:
        if c not in df.columns:
            df[c] = np.nan
    df["price"] = pd.to_numeric(df["price"], errors="coerce")
    df["sqft"] = pd.to_numeric(df["sqft"], errors="coerce")
    df["bhk"] = pd.to_numeric(df["bhk"], errors="coerce")
    df["price_type"] = df["source"].map(PRICE_TYPE_BY_SOURCE)
    missing = {c: int(df[c].isna().sum()) for c in ["price", "sqft", "bhk", "city", "locality", *OPTIONAL_COLUMNS]}
    step("schema_validation", n0, len(df), f"missing values per column: {missing}")

    # --- standardise names
    df["city_raw"] = df["city"]
    df["city"] = df["city"].map(normalize_city)
    df["locality_raw"] = df["locality"]
    df["locality"] = [normalize_locality(l, c) for l, c in zip(df["locality"], df["city"])]
    n_changed = int((df["locality"] != df["locality_raw"].astype(str).str.lower().str.strip()).sum())
    step("standardise_locality_names", len(df), len(df), f"{n_changed} locality strings changed by normalisation")

    # --- resolve the 'Maharashtra-other' label (source B mislabels many Mumbai-region listings)
    is_b = df["source"] == "B_challenge"
    maha = is_b & (df["city"] == "Maharashtra-other")
    cand_cities = ["Mumbai", "Pune", "Nagpur", "Nashik", "Aurangabad"]
    owner: dict[str, set] = {}
    for c in cand_cities:
        for loc in df.loc[is_b & (df["city"] == c), "locality"].unique():
            owner.setdefault(loc, set()).add(c)
    resolved = df.loc[maha, "locality"].map(lambda l: next(iter(owner[l])) if l in owner and len(owner[l]) == 1 else None)
    n_res = int(resolved.notna().sum())
    df.loc[resolved.dropna().index, "city"] = resolved.dropna()
    step("resolve_maharashtra_other", len(df), len(df),
         f"{n_res} of {int(maha.sum())} 'Maharashtra-other' rows reassigned to the single Maharashtra city whose listings use the same locality name; the rest keep the label")

    df["locality_key"] = df["city"] + "|" + df["locality"]
    df["posted_by"] = df["posted_by"].fillna("Unknown").astype(str).str.strip().str.title()
    for c in ["under_construction", "rera", "resale", "ready_to_move"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    # --- impossible values
    sqft_per_bhk = df["sqft"] / df["bhk"].clip(lower=1)
    df["price_per_sqft"] = df["price"] / df["sqft"]
    imp = pd.Series("", index=df.index)
    imp[(df["price"] <= 0) | df["price"].isna()] = "price<=0"
    imp[(df["sqft"] < C.MIN_SQFT) | (df["sqft"] > C.MAX_SQFT)] = "sqft out of range"
    imp[(df["bhk"] < 1) | (df["bhk"] > 10)] = "bhk out of range"
    imp[sqft_per_bhk < C.MIN_SQFT_PER_BHK] = f"under {C.MIN_SQFT_PER_BHK} sqft per bedroom"
    imp[(df["price_per_sqft"] < C.MIN_PPSF) | (df["price_per_sqft"] > C.MAX_PPSF)] = "price per sqft out of range"
    df["impossible_reason"] = imp
    step("flag_impossible_values", len(df), len(df), f"{int((imp != '').sum())} rows flagged: {imp[imp != ''].value_counts().to_dict()}")

    # --- duplicates (same listing content) within each source
    dkey = ["source", "city", "locality", "bhk", "posted_by", "resale", "under_construction", "rera"]
    df["_sqft_r"] = df["sqft"].round(0)
    df["is_duplicate"] = df.duplicated(dkey + ["_sqft_r", "price"], keep="first")
    step("flag_duplicates", len(df), len(df), f"{int(df['is_duplicate'].sum())} exact-content duplicates flagged (first copy kept)")

    # --- coordinate quality (source B carries coordinates; source A only has borrowed centroids)
    df["coord_quality"] = np.where(df["latitude"].notna() & df["longitude"].notna(), "locality_level", "missing")
    df.loc[df.get("coords_source", pd.Series(index=df.index, dtype=object)).eq("locality_centroid_from_B"), "coord_quality"] = "borrowed_centroid"
    has = df["coord_quality"] == "locality_level"
    pt_nloc = df[has].groupby(["latitude", "longitude"])["locality_key"].transform("nunique")
    shared = pd.Series(False, index=df.index)
    shared.loc[pt_nloc.index] = pt_nloc >= C.SHARED_POINT_MIN_LOCALITIES
    good_for_centre = has & ~shared
    cen = df[good_for_centre & is_b].groupby("city")[["latitude", "longitude"]].median()
    dist = haversine_km(df["latitude"], df["longitude"], df["city"].map(cen["latitude"]), df["city"].map(cen["longitude"]))
    lim = np.where(df["city"].isin(C.LARGE_REGIONS), C.COORD_MAX_KM_LARGE_REGION, C.COORD_MAX_KM_FROM_CITY)
    far = has & (dist > lim)
    df.loc[shared & has, "coord_quality"] = "city_level_geocode"
    df.loc[far, "coord_quality"] = "invalid_far_from_city"
    n_shared, n_far = int((shared & has & ~far).sum()), int(far.sum())
    # impute from same-locality valid points only
    valid = df["coord_quality"] == "locality_level"
    loc_cen = df[valid & is_b].groupby("locality_key")[["latitude", "longitude"]].median()
    bad = df["coord_quality"].isin(["city_level_geocode", "invalid_far_from_city"])
    df["latitude_raw"], df["longitude_raw"] = df["latitude"], df["longitude"]
    df.loc[bad, ["latitude", "longitude"]] = np.nan
    can = bad & df["locality_key"].isin(loc_cen.index)
    df.loc[can, "latitude"] = df.loc[can, "locality_key"].map(loc_cen["latitude"])
    df.loc[can, "longitude"] = df.loc[can, "locality_key"].map(loc_cen["longitude"])
    df.loc[can, "coord_quality"] = "locality_imputed"
    df.loc[bad & ~can, "coord_quality"] = "missing"
    step("coordinate_quality", len(df), len(df),
         f"{n_far} rows >{C.COORD_MAX_KM_FROM_CITY:.0f} km ({C.COORD_MAX_KM_LARGE_REGION:.0f} km for large regions) from their city's robust centre; "
         f"{n_shared} rows on points shared by >= {C.SHARED_POINT_MIN_LOCALITIES} localities (city-level geocodes). "
         f"{int(can.sum())} re-imputed from the same locality's valid coordinates, {int((bad & ~can).sum())} left missing")
    df["dist_center_km"] = haversine_km(df["latitude"], df["longitude"], df["city"].map(cen["latitude"]), df["city"].map(cen["longitude"]))

    # --- outliers: investigated, not blindly removed
    df["lppsf"] = np.log(df["price_per_sqft"])
    ok = df["impossible_reason"].eq("") & ~df["is_duplicate"]
    df["z_city"] = np.nan
    df["z_locality"] = np.nan
    for (src, city), g in df[ok].groupby(["source", "city"]):
        if len(g) >= 20:
            df.loc[g.index, "z_city"] = robust_z(g["lppsf"])
    for (src, key), g in df[ok].groupby(["source", "locality_key"]):
        if len(g) >= 8:
            df.loc[g.index, "z_locality"] = robust_z(g["lppsf"])
    zc, zl = df["z_city"].abs(), df["z_locality"].abs()
    # extreme for the city AND not explained by its own locality (when we can check the locality)
    suspicious = (zc > C.OUTLIER_Z_CITY) & ((zl > C.OUTLIER_Z_LOCALITY) | df["z_locality"].isna())
    premium_kept = (zc > C.OUTLIER_Z_CITY) & (zl <= C.OUTLIER_Z_LOCALITY)
    loc_only = (zl > 5.0) & ~suspicious
    df["outlier_flag"] = np.select([suspicious, loc_only, premium_kept], ["suspicious_price", "locality_inconsistent", "premium_consistent_with_locality"], "")
    step("investigate_outliers", len(df), len(df),
         f"{int(suspicious.sum())} suspicious (extreme in city and not supported by locality); {int(loc_only.sum())} extreme vs own locality; "
         f"{int(premium_kept.sum())} extreme for the city but consistent with a premium locality (KEPT)")

    # --- training eligibility
    reasons = np.select(
        [df["is_synthetic"].fillna(0).ne(0) if "is_synthetic" in df else pd.Series(False, index=df.index),
         df["impossible_reason"].ne(""), df["is_duplicate"],
         df["outlier_flag"].isin(["suspicious_price", "locality_inconsistent"]),
         df["source"].ne("B_challenge")],
        ["synthetic", "impossible_value", "duplicate", "suspicious_outlier", "source_A_not_used_for_training"], "")
    df["exclude_reason"] = reasons
    df["train_eligible"] = df["exclude_reason"].eq("")
    step("training_eligibility", len(df), int(df["train_eligible"].sum()),
         f"exclusions: {pd.Series(reasons[reasons != '']).value_counts().to_dict()}")

    keep_cols = ["listing_id", "source", "price_type", "city", "city_raw", "locality", "locality_raw", "locality_key",
                 "posted_by", "under_construction", "rera", "resale", "ready_to_move", "bhk", "sqft", "price", "price_per_sqft",
                 "lppsf", "latitude", "longitude", "latitude_raw", "longitude_raw", "coord_quality", "dist_center_km",
                 "impossible_reason", "is_duplicate", "z_city", "z_locality", "outlier_flag", "exclude_reason", "train_eligible"]
    out = df[keep_cols].reset_index(drop=True)
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "input_rows": n0, "output_rows": len(out), "train_eligible_rows": int(out["train_eligible"].sum()),
        "steps": steps,
        "price_semantics": "`price` is the TOTAL asking price in INR from listings (source B was in lakhs and converted upstream; "
                           "price_per_sqft == price / sqft was verified to floating precision). These are NOT registered transaction prices.",
        "dates": "No listing dates exist in either source, so time-based validation is impossible.",
        "leakage_checks": [
            "legacy dataset columns nbr_*, n10_med ... size_adj and locality_listing_count/confidence were computed on the full data "
            "(including future test rows) and are DROPPED; all v3 features are recomputed from training rows only",
            "ready_to_move is exactly 1 - under_construction in source B (redundant, dropped from features)",
        ],
        "by_source": out.groupby("source").agg(rows=("listing_id", "size"), train_eligible=("train_eligible", "sum")).astype(int).to_dict("index"),
        "coord_quality": out[out.source == "B_challenge"]["coord_quality"].value_counts().to_dict(),
        "outlier_flags": out["outlier_flag"].replace("", "none").value_counts().to_dict(),
        "cities_train_eligible": int(out[out.train_eligible].city.nunique()),
        "localities_train_eligible": int(out[out.train_eligible].locality_key.nunique()),
    }
    return out, report


def run(raw_path: Path = C.RAW_DATASET) -> dict:
    C.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    C.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    raw = pd.read_csv(raw_path, low_memory=False)
    clean_df, report = clean(raw)
    clean_df.to_csv(C.CLEAN_DATASET, index=False, compression="gzip")
    version = "v3-" + sha256_file(raw_path)[:10]
    entry = {"version": version, "created_at": report["generated_at"], "raw_file": raw_path.name, "raw_sha256": sha256_file(raw_path),
             "clean_file": C.CLEAN_DATASET.name, "clean_sha256": sha256_file(C.CLEAN_DATASET), "rows": report["output_rows"],
             "train_eligible_rows": report["train_eligible_rows"], "pipeline": "ml/data_pipeline.py",
             "sources": json.loads(C.DATA_SOURCES.read_text()).get("sources", []) if C.DATA_SOURCES.exists() else []}
    reg = json.loads(C.DATASET_REGISTRY.read_text()) if C.DATASET_REGISTRY.exists() else {"datasets": []}
    reg["datasets"] = [d for d in reg["datasets"] if d["version"] != version] + [entry]
    reg["current"] = version
    C.DATASET_REGISTRY.write_text(json.dumps(reg, indent=1))
    report["dataset_version"] = version
    (C.REPORTS_DIR / "data_quality_report.json").write_text(json.dumps(report, indent=1, default=str))
    return report


def load_clean() -> pd.DataFrame:
    return pd.read_csv(C.CLEAN_DATASET, low_memory=False)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", type=Path, default=C.RAW_DATASET)
    r = run(ap.parse_args().raw)
    print(json.dumps({k: r[k] for k in ["dataset_version", "input_rows", "train_eligible_rows", "coord_quality", "outlier_flags"]}, indent=1))
    for s in r["steps"]:
        print("-", s["step"], s["rows_after"], s["detail"][:300])
