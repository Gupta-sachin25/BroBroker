"""Data-drift monitoring: compares incoming prediction requests with the training distribution."""
from __future__ import annotations

import numpy as np

MIN_REQUESTS = 200


def psi(train_q: list[float], values: np.ndarray) -> float:
    """Population stability index of `values` over the training deciles (`train_q` = 11 quantile edges)."""
    edges = np.unique(np.asarray(train_q, float))
    if len(edges) < 3 or len(values) == 0:
        return 0.0
    edges[0], edges[-1] = -np.inf, np.inf
    exp = np.full(len(edges) - 1, 1.0 / (len(edges) - 1))
    act = np.histogram(values, bins=edges)[0] / len(values)
    act = np.clip(act, 1e-4, None)
    return float(np.sum((act - exp) * np.log(act / exp)))


def drift_report(profile: dict, rows: list[dict]) -> dict:
    n = len(rows)
    if n < MIN_REQUESTS:
        return {"status": "insufficient_data", "requests_logged": n, "min_required": MIN_REQUESTS,
                "note": "Drift is only computed once enough prediction requests have been logged."}
    out = {"status": "ok", "requests_logged": n, "features": {}}
    for f, key in [("logsqft", "logsqft"), ("bhk", "bhk")]:
        if f in profile:
            v = np.array([r[key] for r in rows if r.get(key) is not None], float)
            s = psi(profile[f]["q"], v)
            out["features"][f] = {"psi": round(s, 4), "level": "stable" if s < 0.1 else "moderate" if s < 0.25 else "significant"}
    share = profile.get("city_share", {})
    if share:
        cities = [r.get("city") for r in rows]
        req = {c: cities.count(c) / n for c in set(cities)}
        tv = 0.5 * sum(abs(req.get(c, 0) - share.get(c, 0)) for c in set(req) | set(share))
        out["features"]["city_mix"] = {"total_variation": round(tv, 4), "level": "stable" if tv < 0.2 else "moderate" if tv < 0.4 else "significant",
                                       "unseen_city_share": round(sum(v for c, v in req.items() if c not in share), 4)}
    tiers = [r.get("tier") for r in rows]
    out["coverage_tier_mix"] = {t: round(tiers.count(t) / n, 3) for t in set(tiers)}
    out["alert"] = any(v.get("level") == "significant" for v in out["features"].values())
    return out
