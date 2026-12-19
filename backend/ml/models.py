"""Model wrapper + data-coverage tiers. Kept in its own module so pickled artifacts load in the API process."""
from __future__ import annotations

import numpy as np
import pandas as pd

from ml.features import CAT_FEATURES

TIER_ORDER = ["strong_locality", "some_locality", "nearby_only", "sparse"]


def coverage_tier(X: pd.DataFrame) -> np.ndarray:
    loc_n = np.expm1(X["loc_n_log"].values)
    near = X["d3_cnt"].fillna(0).values
    return np.select([loc_n >= 15, loc_n >= 3, (loc_n >= 1) | (near >= 10)], TIER_ORDER[:3], TIER_ORDER[3])


class Model:
    """Wrapper: categorical handling per algorithm + target transform (log price-per-sqft or log price)."""

    def __init__(self, name, est, target="lppsf", cat_mode="native"):
        self.name, self.est, self.target, self.cat_mode = name, est, target, cat_mode

    def _enc(self, X, fit=False):
        X = X.copy()
        if fit:
            self.cats = {c: sorted(X[c].astype(str).unique()) for c in CAT_FEATURES}
        for c in CAT_FEATURES:
            X[c] = pd.Categorical(X[c].astype(str), categories=self.cats[c])
            if self.cat_mode != "native":
                X[c] = X[c].cat.codes.astype(float)
        if self.cat_mode == "fillna":
            X = X.fillna(-999.0)
        return X

    def fit(self, X, logsqft, lppsf):
        y = lppsf if self.target == "lppsf" else lppsf + logsqft
        self.est.fit(self._enc(X, fit=True), y)
        return self

    def predict_log_price(self, X):
        p = self.est.predict(self._enc(X))
        return p + X["logsqft"].values if self.target == "lppsf" else p


