"""Evaluation metrics and segment reports (shared by training, evaluation and monitoring)."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

MIN_PRICE_FOR_PCT = 1e5   # prices below Rs 1 lakh are excluded from percentage errors (none exist after cleaning)


def metrics(actual, pred) -> dict:
    a, p = np.asarray(actual, float), np.asarray(pred, float)
    if len(a) == 0:
        return {"n": 0}
    m = a >= MIN_PRICE_FOR_PCT
    ape = np.abs(p[m] - a[m]) / a[m]
    return {
        "n": int(len(a)),
        "r2_price": round(float(r2_score(a, p)), 4) if len(a) > 1 else None,
        "r2_log_price": round(float(r2_score(np.log(a), np.log(p))), 4) if len(a) > 1 else None,
        "mae_inr": int(mean_absolute_error(a, p)),
        "rmse_inr": int(np.sqrt(mean_squared_error(a, p))),
        "median_ape_pct": round(float(np.median(ape)) * 100, 2),
        "mape_pct": round(float(np.mean(ape)) * 100, 2),
        "within_10pct": round(float((ape <= 0.10).mean()) * 100, 1),
        "within_20pct": round(float((ape <= 0.20).mean()) * 100, 1),
        "within_30pct": round(float((ape <= 0.30).mean()) * 100, 1),
        "median_bias_pct": round(float(np.median((p - a) / a)) * 100, 2),
    }


def size_band(sqft: pd.Series) -> pd.Series:
    return pd.cut(sqft, [0, 600, 900, 1200, 1600, 2200, 3000, 1e9],
                  labels=["<600", "600-900", "900-1200", "1200-1600", "1600-2200", "2200-3000", "3000+"]).astype(str)


def segment_table(df: pd.DataFrame, by: str, pred_col: str = "pred", actual_col: str = "price", min_n: int = 30) -> list[dict]:
    rows = []
    for k, g in df.groupby(by):
        if len(g) < min_n:
            continue
        r = {by: k}
        r.update(metrics(g[actual_col], g[pred_col]))
        rows.append(r)
    return sorted(rows, key=lambda r: -r["n"])
