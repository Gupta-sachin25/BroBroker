"""Leak-free feature engineering for the BrokerZero v3 price model.

All target-derived statistics (city / locality / neighbour price levels) are computed from a
REFERENCE set that never contains the row being predicted:
  * at inference and for test rows: reference = training rows;
  * for training rows: out-of-fold (GroupKFold by `unit_group`), so a listing never sees its own
    price nor its near-duplicates (same locality + BHK + similar size).
Neighbour features never use listings from the row's own locality (locality stats cover that), so a
property in an unseen locality is handled with the same features (locality stats become missing).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold
from sklearn.neighbors import BallTree

from ml import config as C

CAT_FEATURES = ["city_cat", "posted_by"]
NUM_FEATURES = [
    "logsqft", "bhk", "sqft_per_bhk", "resale", "under_construction", "rera",
    "latitude", "longitude", "dist_center_km", "has_coords",
    "city_med", "city_p25", "city_p75", "city_n_log",
    "loc_n_log", "loc_med", "loc_shrunk", "loc_bhk_med", "loc_bhk_n", "loc_std", "loc_rel_size",
    "n10_med", "n30_med", "n30_wavg", "n30_std", "n100_med", "d1_cnt", "d3_cnt", "d3_med", "d10_med",
    "dmin", "d30", "nbr_bhk_med", "size_adj", "tok_mean", "tok_n_log",
]
FEATURES = CAT_FEATURES + NUM_FEATURES
NBR_COLS = ["n10_med", "n30_med", "n30_wavg", "n30_std", "n100_med", "d1_cnt", "d3_cnt", "d3_med", "d10_med", "dmin", "d30", "nbr_bhk_med", "size_adj"]
SHRINK_K = 5.0
MIN_CITY_ROWS_FOR_OWN_CATEGORY = 30


def unit_group(df: pd.DataFrame) -> pd.Series:
    """Near-duplicate group: same locality, BHK and size within ~5%. Used to keep copies of one project out of both sides."""
    return df["locality_key"] + "|" + df["bhk"].astype(int).astype(str) + "|" + np.round(np.log(df["sqft"]) / 0.05).astype(int).astype(str)


# ----------------------------------------------------------------------------- group statistics
def _city_stats(ref: pd.DataFrame) -> pd.DataFrame:
    g = ref.groupby("city")["lppsf"]
    return pd.DataFrame({"city_med": g.median(), "city_p25": g.quantile(0.25), "city_p75": g.quantile(0.75), "city_n": g.size()})


def _loc_stats(ref: pd.DataFrame):
    g = ref.groupby("locality_key")
    loc = pd.DataFrame({"loc_n": g.size(), "loc_med": g["lppsf"].median(), "loc_mean": g["lppsf"].mean(),
                        "loc_std": g["lppsf"].std(), "loc_med_logsqft": g["logsqft"].median()})
    gb = ref.groupby(["locality_key", "bhk"])["lppsf"]
    locb = pd.DataFrame({"loc_bhk_med": gb.median(), "loc_bhk_n": gb.size()})
    return loc, locb


def _apply_group_stats(q: pd.DataFrame, ref: pd.DataFrame) -> pd.DataFrame:
    cs = _city_stats(ref)
    loc, locb = _loc_stats(ref)
    out = pd.DataFrame(index=q.index)
    for c in ["city_med", "city_p25", "city_p75"]:
        out[c] = q["city"].map(cs[c])
    out["city_n_log"] = np.log1p(q["city"].map(cs["city_n"]).fillna(0))
    # unseen city: fall back to the all-India median so the model still has a level
    glob = ref["lppsf"].median()
    out["city_med"] = out["city_med"].fillna(glob)
    out["city_p25"] = out["city_p25"].fillna(ref["lppsf"].quantile(0.25))
    out["city_p75"] = out["city_p75"].fillna(ref["lppsf"].quantile(0.75))
    n = q["locality_key"].map(loc["loc_n"]).fillna(0)
    out["loc_n_log"] = np.log1p(n)
    out["loc_med"] = q["locality_key"].map(loc["loc_med"])
    mean = q["locality_key"].map(loc["loc_mean"])
    out["loc_shrunk"] = np.where(n > 0, (n * mean.fillna(0) + SHRINK_K * out["city_med"]) / (n + SHRINK_K), np.nan)
    out["loc_std"] = q["locality_key"].map(loc["loc_std"])
    out["loc_rel_size"] = q["logsqft"] - q["locality_key"].map(loc["loc_med_logsqft"])
    idx = pd.MultiIndex.from_arrays([q["locality_key"], q["bhk"]])
    out["loc_bhk_med"] = locb["loc_bhk_med"].reindex(idx).values
    out["loc_bhk_n"] = locb["loc_bhk_n"].reindex(idx).fillna(0).values
    return out


# ----------------------------------------------------------------------------- neighbour features
class NeighbourIndex:
    """Spatial index over reference listings with usable coordinates."""

    def __init__(self, ref: pd.DataFrame, k: int = 250, max_km: float = 30.0):
        r = ref[ref["latitude"].notna() & ref["longitude"].notna()]
        self.k, self.max_km = min(k, max(len(r), 1)), max_km
        self.tree = BallTree(np.radians(r[["latitude", "longitude"]].values), metric="haversine") if len(r) else None
        self.key = r["locality_key"].values
        self.lp = r["lppsf"].values
        self.bhk = r["bhk"].values
        self.ls = r["logsqft"].values

    def features(self, q: pd.DataFrame) -> pd.DataFrame:
        out = np.full((len(q), len(NBR_COLS)), np.nan)
        has = (q["latitude"].notna() & q["longitude"].notna()).values
        if self.tree is None or not has.any():
            return pd.DataFrame(out, columns=NBR_COLS, index=q.index)
        qi = np.where(has)[0]
        dist, idx = self.tree.query(np.radians(q.iloc[qi][["latitude", "longitude"]].values), k=self.k)
        dist = dist * C.EARTH_R_KM
        qk, qb, qls = q["locality_key"].values, q["bhk"].values, q["logsqft"].values
        for j, i in enumerate(qi):
            ok = (self.key[idx[j]] != qk[i]) & (dist[j] <= self.max_km)
            ii, dd = idx[j][ok], dist[j][ok]
            if len(ii) < 5:
                continue
            v = self.lp[ii]
            w = 1.0 / (dd[:30] + 0.3)
            m1, m3, m10 = dd <= 1, dd <= 3, dd <= 10
            sb = self.bhk[ii[:100]] == qb[i]
            row = [np.median(v[:10]), np.median(v[:30]), np.average(v[:30], weights=w), v[:30].std(), np.median(v[:100]),
                   m1.sum(), m3.sum(), np.median(v[m3]) if m3.sum() >= 3 else np.nan, np.median(v[m10]) if m10.sum() >= 3 else np.nan,
                   dd.min(), dd[:30].max(), np.median(v[:100][sb]) if sb.sum() >= 3 else np.nan, np.nan]
            ls = self.ls[ii[:60]]
            if len(ls) >= 10 and ls.std() > 0.05:
                slope = float(np.clip(np.polyfit(ls, v[:60], 1)[0], -0.6, 0.2))
                row[-1] = np.median(v[:60]) + slope * (qls[i] - np.median(ls))
            out[i] = row
        return pd.DataFrame(out, columns=NBR_COLS, index=q.index)


# ----------------------------------------------------------------------------- locality-name tokens
_STOP = {"road", "main", "nagar", "layout", "colony", "phase", "stage", "block", "east", "west", "north", "south", "extension", "extn",
         "new", "old", "near", "the", "of", "and", "street", "cross", "sector", "city", "town", "area", "village", "apartment", "apartments",
         "society", "residency", "enclave", "park", "garden", "gardens", "estate", "complex", "tower", "towers", "plot", "no", "ii", "i", "iii",
         "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "1st", "2nd", "3rd", "4th", "5th", "6th", "7th", "8th", "9th", "on", "in", "at", "by", "off"}


def locality_tokens(locality: str) -> list[str]:
    return sorted({t for t in str(locality).split() if len(t) >= 3 and t not in _STOP and not t.isdigit()})


class TokenStats:
    """Mean log price/sqft of reference listings in the same city whose locality name shares a distinctive token,
    EXCLUDING the query's own locality (so it never sees its own locality's prices)."""

    def __init__(self, ref: pd.DataFrame):
        rows = [(c, t, k, v) for c, k, l, v in zip(ref["city"], ref["locality_key"], ref["locality"], ref["lppsf"]) for t in locality_tokens(l)]
        r = pd.DataFrame(rows, columns=["city", "tok", "key", "v"])
        self.ct = r.groupby(["city", "tok"])["v"].agg(["sum", "count"])
        self.kt = r.groupby(["key", "tok"])["v"].agg(["sum", "count"])

    def features(self, q: pd.DataFrame) -> pd.DataFrame:
        cache: dict = {}
        mean, nlog = np.full(len(q), np.nan), np.zeros(len(q))
        for i, (c, k, l) in enumerate(zip(q["city"], q["locality_key"], q["locality"])):
            if k not in cache:
                s = n = 0.0
                for t in locality_tokens(l):
                    if (c, t) in self.ct.index:
                        cs, cn = self.ct.loc[(c, t)]
                        if (k, t) in self.kt.index:
                            ks, kn = self.kt.loc[(k, t)]
                            cs, cn = cs - ks, cn - kn
                        s, n = s + cs, n + cn
                cache[k] = (s / n if n >= 3 else np.nan, np.log1p(n))
            mean[i], nlog[i] = cache[k]
        return pd.DataFrame({"tok_mean": mean, "tok_n_log": nlog}, index=q.index)


# ----------------------------------------------------------------------------- builder
def base_frame(df: pd.DataFrame, city_categories: set[str]) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    out["city_cat"] = np.where(df["city"].isin(city_categories), df["city"], "Other cities")
    out["posted_by"] = df["posted_by"].fillna("Unknown").astype(str)
    out["logsqft"] = np.log(df["sqft"])
    out["bhk"] = df["bhk"].astype(float)
    out["sqft_per_bhk"] = df["sqft"] / df["bhk"].clip(lower=1)
    for c in ["resale", "under_construction", "rera"]:
        out[c] = pd.to_numeric(df[c], errors="coerce")
    out["latitude"], out["longitude"] = df["latitude"], df["longitude"]
    out["dist_center_km"] = df["dist_center_km"]
    out["has_coords"] = (df["latitude"].notna() & df["longitude"].notna()).astype(float)
    return out


def _prep(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    d["logsqft"] = np.log(d["sqft"])
    return d


class FeatureBuilder:
    """fit(train) stores the reference set; transform(rows) builds features using that reference only."""

    def __init__(self, n_folds: int = 5):
        self.n_folds = n_folds

    def fit(self, train: pd.DataFrame) -> "FeatureBuilder":
        self.ref = _prep(train)
        vc = self.ref["city"].value_counts()
        self.city_categories = set(vc[vc >= MIN_CITY_ROWS_FOR_OWN_CATEGORY].index)
        self.nbr = NeighbourIndex(self.ref)
        self.tok = TokenStats(self.ref)
        return self

    def transform(self, q: pd.DataFrame) -> pd.DataFrame:
        q = _prep(q)
        X = base_frame(q, self.city_categories)
        X = X.join(_apply_group_stats(q, self.ref))
        X = X.join(self.nbr.features(q))
        X = X.join(self.tok.features(q))
        return X[FEATURES]

    def fit_transform_oof(self, train: pd.DataFrame) -> pd.DataFrame:
        """Training-row features with out-of-fold group statistics (grouped by near-duplicate unit group)."""
        self.fit(train)
        t = self.ref
        X = base_frame(t, self.city_categories)
        groups = unit_group(t)
        gs = pd.DataFrame(index=t.index, columns=[c for c in _apply_group_stats(t.head(1), t).columns], dtype=float)
        for tr_i, va_i in GroupKFold(n_splits=self.n_folds).split(t, groups=groups):
            gs.iloc[va_i] = _apply_group_stats(t.iloc[va_i], t.iloc[tr_i]).values
        X = X.join(gs)
        X = X.join(self.nbr.features(t))     # neighbours exclude the row's own locality, so no self-leak
        X = X.join(self.tok.features(t))     # token stats exclude the row's own locality, so no self-leak
        return X[FEATURES]
