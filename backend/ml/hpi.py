"""Official city House Price Index (RBI, base 2022-23 = 100): download, validate, store, version.

    cd /app/backend && python -m ml.hpi                 # fetch the default compiled RBI DBIE file
    cd /app/backend && python -m ml.hpi --file my.csv   # or load a file you downloaded from RBI DBIE yourself

This is a SEPARATE dataset from the listing data. It is an index of registered transactions (RBI compiles it
from registration-authority data); it is never mixed into model training and never used to adjust estimates,
because the listing data has no dates to anchor it to.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from ml import config as C

DEFAULT_URL = "https://measure.thisindianlife.today/data/housing-rbi-2022.csv"
EXTERNAL_DIR = C.DATA_DIR / "external"
RAW_FILE = EXTERNAL_DIR / "rbi_hpi_2022base_raw.csv"
LONG_FILE = EXTERNAL_DIR / "rbi_city_hpi_2022base.csv"
META_FILE = EXTERNAL_DIR / "rbi_city_hpi_2022base.meta.json"
SOURCE = {
    "publisher": "Reserve Bank of India, House Price Index (quarterly, 18 cities, base 2022-23 = 100)",
    "rbi_portal": "https://data.rbi.org.in/DBIE/#/dbie/home  (Statistics > Real Sector > Prices & Wages)",
    "compiled_copy": DEFAULT_URL,
    "compiled_by": "Measure of India (CC BY 4.0), from RBI DBIE report 688",
    "index_type": "official index based on registered transactions (not listing asking prices)",
}
EXPECTED_CITIES = 18


def fiscal_quarter(d: pd.Timestamp) -> str:
    """2022-04-01 -> 'Q1:2022-23' (RBI's own quarter naming)."""
    fy = d.year if d.month >= 4 else d.year - 1
    q = {4: 1, 5: 1, 6: 1, 7: 2, 8: 2, 9: 2, 10: 3, 11: 3, 12: 3, 1: 4, 2: 4, 3: 4}[d.month]
    return f"Q{q}:{fy}-{str(fy + 1)[2:]}"


def parse(raw: pd.DataFrame) -> pd.DataFrame:
    if "date" not in raw.columns:
        raise ValueError("HPI file must have a 'date' column (quarter start) and one column per city")
    df = raw.rename(columns={c: c.split(",")[0].strip() for c in raw.columns})
    long = df.melt(id_vars="date", var_name="city", value_name="index").dropna(subset=["index"])
    long["quarter_start"] = pd.to_datetime(long["date"])
    long["quarter"] = long["quarter_start"].map(fiscal_quarter)
    long["index"] = pd.to_numeric(long["index"], errors="raise")
    return long[["city", "quarter", "quarter_start", "index"]].sort_values(["city", "quarter_start"]).reset_index(drop=True)


def validate(long: pd.DataFrame) -> list[dict]:
    """Internal-consistency checks; raises on failure. Base-year check: each city's 2022-23 quarters must average ~100."""
    checks = []
    n = long.city.nunique()
    checks.append({"check": "city_count", "value": n, "ok": bool(n == EXPECTED_CITIES)})
    base = long[long.quarter.str.endswith("2022-23")].groupby("city")["index"].mean()
    worst = float((base - 100).abs().max())
    checks.append({"check": "base_year_2022_23_mean_is_100", "max_abs_deviation": round(worst, 3), "ok": bool(worst <= 1.0)})
    gaps = 0
    for _, g in long.groupby("city"):
        q = g.quarter_start.sort_values()
        gaps += int(((q.diff().dt.days.dropna() < 80) | (q.diff().dt.days.dropna() > 100)).sum())
    checks.append({"check": "consecutive_quarters", "gaps": gaps, "ok": bool(gaps == 0)})
    rng = (float(long["index"].min()), float(long["index"].max()))
    checks.append({"check": "plausible_range_50_200", "min": rng[0], "max": rng[1], "ok": bool(50 <= rng[0] and rng[1] <= 200)})
    bad = [c for c in checks if not c["ok"]]
    if bad:
        raise ValueError(f"HPI validation failed: {bad}")
    return checks


def run(url: str | None = DEFAULT_URL, file: Path | None = None) -> dict:
    EXTERNAL_DIR.mkdir(parents=True, exist_ok=True)
    if file:
        content = Path(file).read_bytes()
    else:
        req = urllib.request.Request(url, headers={"User-Agent": "BrokerZero-data-pipeline"})
        with urllib.request.urlopen(req, timeout=60) as r:
            content = r.read()
    tmp = EXTERNAL_DIR / "_incoming.csv"
    tmp.write_bytes(content)
    long = parse(pd.read_csv(tmp))
    checks = validate(long)           # only overwrite the stored copy once the new file passes
    tmp.replace(RAW_FILE)
    long.to_csv(LONG_FILE, index=False)
    meta = {**SOURCE, "fetched_from": str(file) if file else url, "fetched_at": datetime.now(timezone.utc).isoformat(),
            "raw_sha256": hashlib.sha256(content).hexdigest(), "cities": sorted(long.city.unique()),
            "first_quarter": long.quarter.iloc[long.quarter_start.argmin()], "last_quarter": long.quarter.iloc[long.quarter_start.argmax()],
            "rows": int(len(long)), "validation": checks}
    META_FILE.write_text(json.dumps(meta, indent=1, default=str))
    reg = json.loads(C.DATASET_REGISTRY.read_text()) if C.DATASET_REGISTRY.exists() else {"datasets": []}
    reg.setdefault("external", {})["rbi_city_hpi_2022base"] = {k: meta[k] for k in ["publisher", "compiled_by", "fetched_at", "raw_sha256", "first_quarter", "last_quarter", "rows"]}
    C.DATASET_REGISTRY.write_text(json.dumps(reg, indent=1))
    return meta


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--file", type=Path)
    m = run(ap.parse_args().url, ap.parse_args().file)
    print(json.dumps({k: m[k] for k in ["first_quarter", "last_quarter", "rows", "validation"]}, indent=1, default=str))
