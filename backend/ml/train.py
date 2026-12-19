"""Reproducible training + model selection for the BrokerZero v3 price model.

    cd /app/backend && python -m ml.train            # full run: experiments, test, intervals, artifact, reports
    cd /app/backend && python -m ml.train --quick    # fewer candidates (smoke test of the pipeline)

Protocol
  1. Fixed, saved split of clean source-B rows: 15% of LOCALITIES held out entirely (unseen-locality test),
     then 15% of near-duplicate unit groups of the remaining localities (known-locality test). The rest = TRAIN.
     The TEST set is touched exactly once, after the model is chosen.
  2. Model selection on TRAIN only: the same two-way split is repeated inside TRAIN with 3 different seeds
     (3-fold repeated group cross-validation). Every candidate sees identical folds and features.
  3. Prediction intervals: Mondrian split-conformal on out-of-fold log residuals per data-coverage tier
     (computed inside TRAIN), then coverage is VERIFIED on TEST.
  4. Promotion gate: v3 replaces v2 only if it beats the legacy recipe re-trained on the same TRAIN split on
     median APE AND within-20% on TEST. The legacy artifact is never deleted.
"""
from __future__ import annotations

import argparse
import json
import logging
import time
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesRegressor, GradientBoostingRegressor, HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.model_selection import GroupShuffleSplit

from ml import config as C
from ml import legacy_recipe
from ml.data_pipeline import load_clean
from ml.features import FEATURES, FeatureBuilder, unit_group
from ml.models import TIER_ORDER, Model, coverage_tier
from ml.metrics import metrics, segment_table, size_band

log = logging.getLogger("ml.train")

try:
    import lightgbm as lgb
except Exception:  # pragma: no cover
    lgb = None

# ----------------------------------------------------------------------------- split
def two_way_split(df: pd.DataFrame, seed: int, frac: float = 0.15):
    """Return (train_idx, unseen_idx, known_idx) positional arrays."""
    pos = np.arange(len(df))
    rest, unseen = next(GroupShuffleSplit(n_splits=1, test_size=frac, random_state=seed).split(pos, groups=df["locality_key"].values))
    sub = df.iloc[rest]
    tr, kn = next(GroupShuffleSplit(n_splits=1, test_size=frac, random_state=seed + 1).split(np.arange(len(sub)), groups=unit_group(sub).values))
    return rest[tr], unseen, rest[kn]


# ----------------------------------------------------------------------------- models
def candidates(quick=False) -> dict:
    hgb = lambda **kw: HistGradientBoostingRegressor(categorical_features="from_dtype", random_state=C.RANDOM_STATE, **kw)
    c = {
        "hgb_abs_lppsf": lambda: Model("hgb_abs_lppsf", hgb(loss="absolute_error", max_iter=700, learning_rate=0.05)),
        "hgb_sq_lppsf": lambda: Model("hgb_sq_lppsf", hgb(max_iter=600, learning_rate=0.04, max_leaf_nodes=31, min_samples_leaf=30, l2_regularization=1.0)),
        "hgb_abs_logprice": lambda: Model("hgb_abs_logprice", hgb(loss="absolute_error", max_iter=700, learning_rate=0.05), target="logprice"),
    }
    if lgb is not None:
        base = dict(n_estimators=1200, learning_rate=0.03, num_leaves=31, min_child_samples=30, subsample=0.8, subsample_freq=1,
                    colsample_bytree=0.7, reg_lambda=1.0, random_state=C.RANDOM_STATE, verbose=-1, n_jobs=8)
        c["lgbm_l2_lppsf"] = lambda: Model("lgbm_l2_lppsf", lgb.LGBMRegressor(**base))
        c["lgbm_huber_lppsf"] = lambda: Model("lgbm_huber_lppsf", lgb.LGBMRegressor(objective="huber", alpha=0.3, **base))
        c["lgbm_l1_lppsf"] = lambda: Model("lgbm_l1_lppsf", lgb.LGBMRegressor(objective="l1", **base))
    if not quick:
        c["random_forest"] = lambda: Model("random_forest", RandomForestRegressor(n_estimators=400, min_samples_leaf=3, max_features=0.4, n_jobs=8, random_state=C.RANDOM_STATE), cat_mode="codes")
        c["extra_trees"] = lambda: Model("extra_trees", ExtraTreesRegressor(n_estimators=500, min_samples_leaf=3, max_features=0.5, n_jobs=8, random_state=C.RANDOM_STATE), cat_mode="codes")
        c["sk_gradient_boosting"] = lambda: Model("sk_gradient_boosting", GradientBoostingRegressor(loss="huber", n_estimators=500, max_depth=5, learning_rate=0.05, subsample=0.8, random_state=C.RANDOM_STATE), cat_mode="fillna")
    return c


def tuning_grid() -> dict:
    """Small hyper-parameter search for the two boosting families (evaluated with the same CV)."""
    g = {}
    for lr, leaves, mcs in [(0.02, 15, 50), (0.03, 63, 20), (0.05, 31, 50)]:
        g[f"hgb_abs_lppsf_lr{lr}_l{leaves}_m{mcs}"] = (lambda lr=lr, leaves=leaves, mcs=mcs: Model(
            "hgb", HistGradientBoostingRegressor(loss="absolute_error", max_iter=1500, learning_rate=lr, max_leaf_nodes=leaves,
                                                 min_samples_leaf=mcs, categorical_features="from_dtype", random_state=C.RANDOM_STATE)))
    if lgb is not None:
        for lr, leaves, mcs, cs in [(0.02, 15, 50, 0.6), (0.03, 63, 20, 0.7), (0.02, 31, 40, 0.5)]:
            g[f"lgbm_huber_lr{lr}_l{leaves}_m{mcs}_c{cs}"] = (lambda lr=lr, leaves=leaves, mcs=mcs, cs=cs: Model(
                "lgbm", lgb.LGBMRegressor(objective="huber", alpha=0.3, n_estimators=2000, learning_rate=lr, num_leaves=leaves,
                                          min_child_samples=mcs, subsample=0.8, subsample_freq=1, colsample_bytree=cs, reg_lambda=1.0,
                                          random_state=C.RANDOM_STATE, verbose=-1, n_jobs=8)))
    return g


# ----------------------------------------------------------------------------- helpers
def build(train: pd.DataFrame, evals: list[pd.DataFrame]):
    fb = FeatureBuilder()
    Xtr = fb.fit_transform_oof(train)
    return fb, Xtr, [fb.transform(e) for e in evals]


def score_block(actual, logp, unseen_mask) -> dict:
    p = np.exp(logp)
    return {"all": metrics(actual, p), "unseen_locality": metrics(actual[unseen_mask], p[unseen_mask]),
            "known_locality": metrics(actual[~unseen_mask], p[~unseen_mask])}


def run_cv(D: pd.DataFrame, cands: dict, seeds=(11, 22, 33)):
    """Repeated two-way group CV inside TRAIN. Returns per-candidate mean metrics + OOF residuals of each candidate."""
    res = {k: [] for k in cands}
    oof = {k: [] for k in cands}
    for s in seeds:
        t0 = time.time()
        tr, un, kn = two_way_split(D, seed=s)
        va = np.concatenate([un, kn])
        dtr, dva = D.iloc[tr], D.iloc[va]
        fb, Xtr, (Xva,) = build(dtr, [dva])
        unseen = ~dva["locality_key"].isin(set(dtr["locality_key"])).values
        tiers = coverage_tier(Xva)
        for k, mk in cands.items():
            m = mk().fit(Xtr, Xtr["logsqft"].values, dtr["lppsf"].values)
            lp = m.predict_log_price(Xva)
            res[k].append(score_block(dva["price"].values, lp, unseen))
            oof[k].append(pd.DataFrame({"tier": tiers, "log_resid": np.log(dva["price"].values) - lp, "unseen": unseen}))
        log.info("cv seed %s done in %.0fs", s, time.time() - t0)
    summary = {}
    for k, blocks in res.items():
        summary[k] = {part: {m: round(float(np.mean([b[part][m] for b in blocks])), 3) for m in
                             ["median_ape_pct", "mape_pct", "within_10pct", "within_20pct", "within_30pct", "r2_price", "r2_log_price"]}
                      for part in ["all", "unseen_locality", "known_locality"]}
        summary[k]["all"]["median_ape_std_across_folds"] = round(float(np.std([b["all"]["median_ape_pct"] for b in blocks])), 3)
    return summary, {k: pd.concat(v, ignore_index=True) for k, v in oof.items()}


def conformal_table(oof: pd.DataFrame, alpha=(0.10, 0.90)) -> dict:
    """Per-tier empirical quantiles of log(actual/pred) -> multiplicative 80% interval + typical error."""
    tab = {}
    for t in TIER_ORDER:
        r = oof.loc[oof.tier == t, "log_resid"].values
        if len(r) < 50:
            r = oof["log_resid"].values
        lo, hi = np.quantile(r, alpha)
        tab[t] = {"n_calibration": int((oof.tier == t).sum()), "low_ratio": round(float(np.exp(lo)), 4), "high_ratio": round(float(np.exp(hi)), 4),
                  "median_ratio": round(float(np.exp(np.median(r))), 4),
                  "typical_abs_pct_error": round(float(np.median(np.abs(np.exp(r) - 1))) * 100, 1)}
    return tab


def reliability_label(typical_err_pct: float) -> str:
    return "High" if typical_err_pct <= 12.5 else ("Medium" if typical_err_pct <= 17.5 else "Low")


# ----------------------------------------------------------------------------- main
def main(quick=False):
    t_start = time.time()
    C.ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    C.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    allc = load_clean()
    D = allc[allc.train_eligible & (allc.source == "B_challenge")].reset_index(drop=True)
    raw = pd.read_csv(C.RAW_DATASET, low_memory=False)
    raw = raw[raw.source == "B_challenge"]
    dataset_version = json.loads(C.DATASET_REGISTRY.read_text())["current"]

    # 1. fixed split, saved for reproducibility
    tr_i, un_i, kn_i = two_way_split(D, seed=C.RANDOM_STATE)
    TR = D.iloc[tr_i].reset_index(drop=True)
    TE = D.iloc[np.concatenate([un_i, kn_i])].reset_index(drop=True)
    C.SPLIT_FILE.write_text(json.dumps({"dataset_version": dataset_version, "seed": C.RANDOM_STATE, "train_ids": TR.listing_id.tolist(),
                                        "test_ids": TE.listing_id.tolist()}))
    te_unseen = ~TE["locality_key"].isin(set(TR["locality_key"])).values
    log.info("train %d  test %d (unseen-locality %d)", len(TR), len(TE), te_unseen.sum())

    # 2. model selection by repeated group CV inside TRAIN
    cands = candidates(quick)
    if not quick:
        cands.update(tuning_grid())
    cv_summary, oof = run_cv(TR, cands, seeds=(11,) if quick else (11, 22, 33))
    ranked = sorted(cv_summary, key=lambda k: (cv_summary[k]["all"]["median_ape_pct"], -cv_summary[k]["all"]["within_20pct"]))
    log.info("CV ranking: %s", [(k, cv_summary[k]["all"]["median_ape_pct"]) for k in ranked[:6]])

    # ensemble of the two best distinct families (decided on CV, not on test)
    best1 = ranked[0]
    best2 = next(k for k in ranked[1:] if k.split("_")[0] != best1.split("_")[0])
    ens_oof = oof[best1].copy()
    ens_oof["log_resid"] = (oof[best1]["log_resid"].values + oof[best2]["log_resid"].values) / 2
    ens_med = float(np.median(np.abs(np.exp(ens_oof["log_resid"]) - 1))) * 100
    single_med = float(np.median(np.abs(np.exp(oof[best1]["log_resid"]) - 1))) * 100
    use_ensemble = ens_med < single_med - 0.2
    chosen = [best1, best2] if use_ensemble else [best1]
    chosen_oof = ens_oof if use_ensemble else oof[best1]
    log.info("chosen %s (ensemble OOF %.2f vs single %.2f)", chosen, ens_med, single_med)

    # 3. final fit on TRAIN, single evaluation on TEST
    fb, Xtr, (Xte,) = build(TR, [TE])
    models = [cands[k]().fit(Xtr, Xtr["logsqft"].values, TR["lppsf"].values) for k in chosen]
    lp_te = np.mean([m.predict_log_price(Xte) for m in models], axis=0)
    v3 = score_block(TE["price"].values, lp_te, te_unseen)

    # baselines and legacy on the same TEST rows
    tr_leg, te_leg = legacy_recipe.legacy_frame(TR.listing_id, raw), legacy_recipe.legacy_frame(TE.listing_id, raw)
    lp_leg = np.log(legacy_recipe.fit_predict(tr_leg, te_leg))
    legacy_retrained = score_block(TE["price"].values, lp_leg, te_unseen)
    lp_ship = np.log(legacy_recipe.shipped_predict(te_leg, raw))
    legacy_shipped = score_block(TE["price"].values, lp_ship, te_unseen)
    base_city = score_block(TE["price"].values, Xte["city_med"].values + Xte["logsqft"].values, te_unseen)
    loc_or_nbr = Xte["loc_shrunk"].fillna(Xte["n30_med"]).fillna(Xte["city_med"]).values
    base_loc = score_block(TE["price"].values, loc_or_nbr + Xte["logsqft"].values, te_unseen)

    # 4. conformal intervals (calibrated on TRAIN OOF residuals), verified on TEST
    conf = conformal_table(chosen_oof)
    te_tier = coverage_tier(Xte)
    ratio = TE["price"].values / np.exp(lp_te)
    cover = {}
    for t in TIER_ORDER:
        mk = te_tier == t
        if mk.sum():
            inside = (ratio[mk] >= conf[t]["low_ratio"]) & (ratio[mk] <= conf[t]["high_ratio"])
            cover[t] = {"n_test": int(mk.sum()), "nominal": 80.0, "empirical_coverage_pct": round(float(inside.mean()) * 100, 1),
                        "test_median_ape_pct": metrics(TE["price"].values[mk], np.exp(lp_te[mk]))["median_ape_pct"]}
    for t in TIER_ORDER:
        conf[t]["reliability"] = reliability_label(conf[t]["typical_abs_pct_error"])

    # 5. promotion gate
    promote = (v3["all"]["median_ape_pct"] < legacy_retrained["all"]["median_ape_pct"]) and (v3["all"]["within_20pct"] > legacy_retrained["all"]["within_20pct"])

    # 6. segment reports on TEST
    seg = TE.assign(pred=np.exp(lp_te), pred_legacy=np.exp(lp_leg), size_band=size_band(TE["sqft"]), bhk_group=TE["bhk"].clip(upper=5).astype(int).astype(str),
                    regime=np.where(te_unseen, "unseen_locality", "known_locality"), coverage_tier=te_tier,
                    property_status=np.where(TE["under_construction"] == 1, "under_construction", np.where(TE["resale"] == 1, "resale_ready", "new_ready")))
    segments = {by: segment_table(seg, by) for by in ["city", "bhk_group", "size_band", "property_status", "posted_by", "regime", "coverage_tier"]}
    segments_legacy = {by: segment_table(seg, by, pred_col="pred_legacy") for by in ["city", "regime"]}
    segments["locality_top"] = segment_table(seg[~te_unseen], "locality_key", min_n=15)[:40]
    seg["ape"] = np.abs(seg.pred - seg.price) / seg.price
    worst = seg.sort_values("ape", ascending=False).head(25)[["listing_id", "city", "locality", "bhk", "sqft", "price", "pred", "ape", "coverage_tier"]]
    seg[["listing_id", "city", "locality_key", "bhk", "sqft", "price", "pred", "pred_legacy", "regime", "coverage_tier"]].to_csv(C.REPORTS_DIR / "test_predictions_v3.csv", index=False)

    # permutation-style global importance (drop in median APE when a feature is shuffled), on a test sample
    rng = np.random.default_rng(C.RANDOM_STATE)
    samp = rng.choice(len(Xte), size=min(3000, len(Xte)), replace=False)
    Xs, ys = Xte.iloc[samp].reset_index(drop=True), TE["price"].values[samp]
    base_err = np.median(np.abs(np.exp(np.mean([m.predict_log_price(Xs) for m in models], axis=0)) - ys) / ys)
    groups = {"locality price level": ["loc_med", "loc_shrunk", "loc_bhk_med", "loc_std", "loc_n_log", "loc_bhk_n", "loc_rel_size"],
              "nearby listings' price level": ["n10_med", "n30_med", "n30_wavg", "n30_std", "n100_med", "d3_med", "d10_med", "nbr_bhk_med", "size_adj", "d1_cnt", "d3_cnt", "dmin", "d30"],
              "city price level": ["city_med", "city_p25", "city_p75", "city_n_log", "city_cat"],
              "size": ["logsqft", "sqft_per_bhk"], "bedrooms": ["bhk"], "location coordinates": ["latitude", "longitude", "dist_center_km", "has_coords"],
              "locality name similarity": ["tok_mean", "tok_n_log"], "construction status": ["under_construction", "resale"], "RERA": ["rera"], "posted by": ["posted_by"]}
    importance = {}
    for gname, cols in groups.items():
        Xp = Xs.copy()
        perm = rng.permutation(len(Xp))
        for c in cols:
            Xp[c] = Xp[c].values[perm]
        e = np.median(np.abs(np.exp(np.mean([m.predict_log_price(Xp) for m in models], axis=0)) - ys) / ys)
        importance[gname] = round(float(e - base_err) * 100, 2)
    importance = dict(sorted(importance.items(), key=lambda kv: -kv[1]))

    # 7. production artifact: same recipe refit on TRAIN+TEST (all eligible rows); test metrics above are the evidence
    version = "v3." + datetime.now(timezone.utc).strftime("%Y%m%d%H%M")
    fb_all = FeatureBuilder()
    X_all = fb_all.fit_transform_oof(D)
    prod_models = [cands[k]().fit(X_all, X_all["logsqft"].values, D["lppsf"].values) for k in chosen]
    train_profile = {c: {"q": [float(x) for x in np.nanquantile(X_all[c].astype(float), np.linspace(0, 1, 11))]} for c in
                     ["logsqft", "bhk", "city_med", "loc_n_log", "n30_med", "dist_center_km"]}
    train_profile["city_share"] = D["city"].value_counts(normalize=True).round(5).to_dict()
    card = {
        "version": version, "created_at": datetime.now(timezone.utc).isoformat(), "dataset_version": dataset_version,
        "algorithm": " + ".join(chosen) + (" (mean of log predictions)" if use_ensemble else ""),
        "target": "log(price per sqft); price = exp(prediction) * sqft",
        "features": FEATURES, "training_rows_production": int(len(D)), "train_rows_eval": int(len(TR)), "test_rows": int(len(TE)),
        "test_unseen_locality_rows": int(te_unseen.sum()),
        "test_design": "untouched test: 15% of localities held out entirely + 15% of near-duplicate unit groups from the other localities",
        "test_metrics": v3, "legacy_retrained_test_metrics": legacy_retrained, "legacy_shipped_test_metrics_contaminated": legacy_shipped,
        "baseline_city_median": base_city, "baseline_locality_or_neighbour_median": base_loc,
        "intervals": {"method": "Mondrian split-conformal on out-of-fold log residuals per data-coverage tier (80% nominal)", "tiers": conf, "test_coverage": cover,
                      "reliability_rule": "High if out-of-fold typical error <= 12.5%, Medium if <= 17.5%, otherwise Low"},
        "importance_pct_points_median_ape_increase": importance,
        "promoted_over_legacy": bool(promote),
        "price_type": "asking prices from listings (not registered transaction prices)",
        "data_dates": "no listing dates in the source files; time-based validation not possible",
    }
    joblib.dump({"models": prod_models, "feature_builder": fb_all, "features": FEATURES, "card": card, "train_profile": train_profile},
                C.CURRENT_MODEL_FILE if promote else C.ARTIFACTS_DIR / f"brokerzero_model_{version}_not_promoted.joblib", compress=3)
    (C.ARTIFACTS_DIR / "model_card_v3.json").write_text(json.dumps(card, indent=1))
    reg = json.loads(C.MODEL_REGISTRY.read_text()) if C.MODEL_REGISTRY.exists() else {"models": []}
    reg["models"].append({"version": version, "file": C.CURRENT_MODEL_FILE.name if promote else f"brokerzero_model_{version}_not_promoted.joblib",
                          "dataset_version": dataset_version, "algorithm": card["algorithm"], "test_all": v3["all"], "promoted": bool(promote),
                          "created_at": card["created_at"]})
    if not any(m["version"] == "v2-legacy" for m in reg["models"]):
        reg["models"].insert(0, {"version": "v2-legacy", "file": "../legacy/brokerzero_final_model_v2.joblib", "algorithm": "HistGradientBoosting abs loss, log(price)",
                                 "test_all_retrained_on_v3_split": legacy_retrained["all"], "promoted": False, "role": "backup"})
    if promote:
        reg["current"] = version
    C.MODEL_REGISTRY.write_text(json.dumps(reg, indent=1))

    evaluation = {"version": version, "cv_summary_train_only": cv_summary, "cv_ranking": ranked, "chosen": chosen, "ensemble_oof_median_ape": round(ens_med, 2),
                  "single_oof_median_ape": round(single_med, 2), "test": {"v3": v3, "legacy_v2_retrained_same_split": legacy_retrained,
                  "legacy_v2_shipped_artifact (trained on test rows, optimistic)": legacy_shipped, "baseline_city_median_ppsf": base_city,
                  "baseline_locality_or_neighbour_median_ppsf": base_loc},
                  "segments_v3": segments, "segments_legacy": segments_legacy, "worst_25_test_errors": worst.round(3).to_dict("records"),
                  "intervals": card["intervals"], "importance": importance, "promoted": bool(promote), "runtime_s": round(time.time() - t_start)}
    (C.REPORTS_DIR / "evaluation_report_v3.json").write_text(json.dumps(evaluation, indent=1, default=str))
    return evaluation


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ev = main(quick=ap.parse_args().quick)
    for k, v in ev["test"].items():
        print(f"{k:60s} all={v['all']['median_ape_pct']}% w20={v['all']['within_20pct']} r2={v['all']['r2_price']} | unseen={v['unseen_locality']['median_ape_pct']}% | known={v['known_locality']['median_ape_pct']}%")
    print("chosen:", ev["chosen"], "promoted:", ev["promoted"], "runtime", ev["runtime_s"])
