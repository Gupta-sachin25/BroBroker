"""Serves the official RBI city House Price Index next to estimates (loaded once, read-only)."""
from __future__ import annotations

import json
import logging
from functools import lru_cache

import pandas as pd

from ml import hpi as H

log = logging.getLogger("services.hpi")

# BrokerZero city label -> RBI HPI city. Only same-city / same-district matches; no proxies (e.g. Gurgaon is NOT mapped to Delhi).
CITY_MAP = {"Bangalore": "Bangalore", "Bengaluru": "Bangalore", "Noida": "Gautam Buddha Nagar", "Greater Noida": "Gautam Buddha Nagar",
            "Secunderabad": "Hyderabad", "Hyderabad": "Hyderabad", "Delhi": "Delhi", "New Delhi": "Delhi", "Trivandrum": "Thiruvananthapuram"}
NOTE = ("Official RBI index of registered-transaction prices for the whole city (not this locality). It is shown for context only and is NOT "
        "applied to the estimate: the listing data behind the estimate has no dates, so it cannot be anchored to a quarter.")


class HPIService:
    def __init__(self):
        self.available = H.LONG_FILE.exists()
        if not self.available:
            log.warning("RBI HPI file missing; run `python -m ml.hpi`")
            self.df, self.meta = pd.DataFrame(columns=["city", "quarter", "quarter_start", "index"]), {}
            return
        self.df = pd.read_csv(H.LONG_FILE, parse_dates=["quarter_start"])
        self.meta = json.loads(H.META_FILE.read_text()) if H.META_FILE.exists() else {}
        self.cities = set(self.df.city)

    def hpi_city(self, city: str) -> str | None:
        c = CITY_MAP.get(city, city)
        return c if self.available and c in self.cities else None

    def series(self, city: str) -> pd.DataFrame | None:
        c = self.hpi_city(city)
        return None if c is None else self.df[self.df.city == c].sort_values("quarter_start")

    def summary(self, city: str, last_n: int = 8) -> dict:
        s = self.series(city)
        if s is None:
            return {"available": False, "reason": f"RBI publishes the House Price Index for 18 cities only; {city} is not one of them."
                    if self.available else "RBI HPI file has not been loaded."}
        latest, idx = s.iloc[-1], s.set_index("quarter")["index"]
        yr = s[s.quarter_start == latest.quarter_start - pd.DateOffset(years=1)]
        yoy = round((latest["index"] / yr["index"].iloc[0] - 1) * 100, 1) if len(yr) else None
        return {"available": True, "hpi_city": latest.city, "base": "2022-23 = 100", "latest_quarter": latest.quarter, "latest_index": float(latest["index"]),
                "yoy_change_pct": yoy, "change_since_2022_23_pct": round(float(latest["index"]) - 100, 1),
                "recent": [{"quarter": q, "index": float(v)} for q, v in idx.tail(last_n).items()],
                "source": self.meta.get("publisher", "Reserve Bank of India HPI"), "data_type": "Official index (registered transactions)", "note": NOTE}


@lru_cache(maxsize=1)
def get_hpi_service() -> HPIService:
    return HPIService()
