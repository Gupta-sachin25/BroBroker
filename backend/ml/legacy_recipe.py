"""Legacy (v2) recipe, reproduced verbatim from legacy/final_model2.py + legacy/nbr.py so it can be
re-trained on the v3 training split and compared with v3 on the SAME untouched test set."""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OrdinalEncoder, TargetEncoder

from ml import config as C

sys.path.insert(0, str(C.LEGACY_DIR))
from nbr import hav, multi_nbr  # noqa: E402  (legacy helper, unchanged)

CAT = ["city_model", "posted_by"]
BASE_NUM = ["sqft", "logsqft", "bhk", "resale", "under_construction", "ready_to_move", "rera", "latitude", "longitude", "dist_center_km"]


def legacy_frame(ids: pd.Series, raw: pd.DataFrame) -> pd.DataFrame:
    """Legacy columns (raw coordinates, legacy city/locality grouping) for the given listing ids."""
    d = raw.set_index("listing_id").loc[ids.values].reset_index()
    d["posted_by"] = d["posted_by"].fillna("NA")
    d["logsqft"] = np.log(d["sqft"])
    return d


def _model():
    pre = ColumnTransformer([("c", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1), CAT),
                             ("l", TargetEncoder(), ["locality_model"])], remainder="passthrough")
    return Pipeline([("p", pre), ("m", HistGradientBoostingRegressor(loss="absolute_error", max_iter=700, learning_rate=.05,
                                                                       categorical_features=[0, 1], random_state=7))])


def _X(df, F):
    return pd.concat([df[CAT + ["locality_model"] + BASE_NUM].reset_index(drop=True), F.reset_index(drop=True)], axis=1)


def fit_predict(train: pd.DataFrame, test: pd.DataFrame) -> np.ndarray:
    tr, te = train.copy(), test.copy()
    cen = tr.groupby("city")[["latitude", "longitude"]].median()
    for d in (tr, te):
        d["dist_center_km"] = hav(d.latitude, d.longitude, d.city.map(cen.latitude), d.city.map(cen.longitude))
    tr = tr.reset_index(drop=True)
    te = te.reset_index(drop=True)
    m = _model().fit(_X(tr, multi_nbr(tr, tr)), np.log(tr.price))
    return np.exp(m.predict(_X(te, multi_nbr(te, tr))))


def shipped_predict(test: pd.DataFrame, ref: pd.DataFrame) -> np.ndarray:
    """The shipped v2 artifact (trained on ALL source-B rows, so test rows were in its training data)."""
    import joblib
    b = joblib.load(C.LEGACY_MODEL)
    te = test.reset_index(drop=True).copy()
    cen = ref.groupby("city")[["latitude", "longitude"]].median()
    te["dist_center_km"] = hav(te.latitude, te.longitude, te.city.map(cen.latitude), te.city.map(cen.longitude))
    X = _X(te, multi_nbr(te, ref.reset_index(drop=True)))[b["features"]]
    return np.exp(b["model"].predict(X))
