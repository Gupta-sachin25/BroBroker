"""In-process tests: data pipeline, leak-free features, model artifact, negotiation engine (no server needed)."""
import json

import numpy as np
import pandas as pd
import pytest

from ml import config as C
from ml.data_pipeline import clean, normalize_locality, validate_schema
from ml.features import FEATURES, FeatureBuilder
from ml.metrics import metrics
from ml.models import Model
from services import negotiation as N


@pytest.fixture(scope="module")
def raw():
    return pd.read_csv(C.RAW_DATASET, low_memory=False)


@pytest.fixture(scope="module")
def cleaned():
    return pd.read_csv(C.CLEAN_DATASET, low_memory=False)


# ---------------------------------------------------------------- data pipeline
def test_normalize_locality():
    assert normalize_locality("Chembur (East)", "Mumbai") == "chembur east"
    assert normalize_locality("Sector-40 Chandigarh", "Chandigarh") == "sector 40"
    assert normalize_locality("  Whitefield  ", None) == "whitefield"


def test_validate_schema_rejects_bad_inputs(raw):
    assert validate_schema(raw) == []
    assert any("missing required column" in p for p in validate_schema(raw.drop(columns=["price"])))
    bad = raw.head(5).copy()
    bad["source"] = "scraped_unknown"
    assert any("unknown source" in p for p in validate_schema(bad))
    syn = raw.head(5).copy()
    syn["is_synthetic"] = 1
    assert any("synthetic" in p for p in validate_schema(syn))


def test_clean_flags_impossible_and_duplicates(raw):
    sample = raw[raw.source == "B_challenge"].head(300).copy()
    dup = sample.iloc[[0]].copy()
    dup["listing_id"] = "TEST_DUP"
    tiny = sample.iloc[[1]].copy()
    tiny["listing_id"], tiny["sqft"], tiny["bhk"] = "TEST_TINY", 260.0, 4       # 65 sq ft per bedroom: impossible
    out, rep = clean(pd.concat([sample, dup, tiny], ignore_index=True))
    assert bool(out.loc[out.listing_id == "TEST_DUP", "is_duplicate"].iloc[0])
    assert "bedroom" in out.loc[out.listing_id == "TEST_TINY", "impossible_reason"].iloc[0]
    assert not out.loc[out.listing_id.isin(["TEST_DUP", "TEST_TINY"]), "train_eligible"].any()
    assert [s["step"] for s in rep["steps"]][0] == "schema_validation"


def test_clean_dataset_properties(cleaned):
    b = cleaned[cleaned.train_eligible]
    assert (b.source == "B_challenge").all()
    assert (b.price_type == "asking_price").all()
    assert b.listing_id.is_unique
    assert ((b.sqft >= C.MIN_SQFT) & (b.sqft <= C.MAX_SQFT)).all()
    # bad geocodes were removed: every remaining coordinate is close to its city
    valid = cleaned[cleaned.coord_quality == "locality_level"]
    assert (valid.dist_center_km <= C.COORD_MAX_KM_LARGE_REGION + 1).all()


# ---------------------------------------------------------------- leakage
def test_oof_features_do_not_see_own_price(cleaned):
    d = cleaned[cleaned.train_eligible & (cleaned.city == "Bangalore")].head(1500).reset_index(drop=True)
    X1 = FeatureBuilder(n_folds=5).fit_transform_oof(d)
    d2 = d.copy()
    d2.loc[0, "lppsf"] += 2.0           # change ONLY row 0's target
    X2 = FeatureBuilder(n_folds=5).fit_transform_oof(d2)
    target_cols = ["loc_med", "loc_shrunk", "loc_bhk_med", "n10_med", "n30_med", "tok_mean", "city_med"]
    pd.testing.assert_series_equal(X1.loc[0, target_cols], X2.loc[0, target_cols], check_names=False)


def test_retraining_pipeline_small(cleaned):
    """Feature build + fit + predict on a small slice: the retraining code path works end to end."""
    import lightgbm as lgb
    d = cleaned[cleaned.train_eligible & cleaned.city.isin(["Pune", "Chennai"])].reset_index(drop=True)
    tr, te = d.iloc[: int(len(d) * 0.8)], d.iloc[int(len(d) * 0.8):]
    fb = FeatureBuilder()
    Xtr = fb.fit_transform_oof(tr)
    Xte = fb.transform(te)
    assert list(Xtr.columns) == FEATURES
    m = Model("t", lgb.LGBMRegressor(n_estimators=200, verbose=-1)).fit(Xtr, Xtr.logsqft.values, tr.lppsf.values)
    r = metrics(te.price.values, np.exp(m.predict_log_price(Xte)))
    assert r["median_ape_pct"] < 30


# ---------------------------------------------------------------- model artifact + evidence
def test_model_card_and_registry():
    card = json.loads((C.ARTIFACTS_DIR / "model_card_v3.json").read_text())
    reg = json.loads(C.MODEL_REGISTRY.read_text())
    assert card["promoted_over_legacy"] is True
    assert card["test_metrics"]["all"]["median_ape_pct"] < card["legacy_retrained_test_metrics"]["all"]["median_ape_pct"]
    assert reg["current"] == card["version"]
    assert any(m["version"] == "v2-legacy" for m in reg["models"])
    assert C.LEGACY_MODEL.exists()          # legacy model kept as backup


def test_unseen_test_records_metrics_reproducible():
    """Recompute the headline test metric from the saved held-out predictions (not from training data)."""
    card = json.loads((C.ARTIFACTS_DIR / "model_card_v3.json").read_text())
    t = pd.read_csv(C.REPORTS_DIR / "test_predictions_v3.csv")
    split = json.loads(C.SPLIT_FILE.read_text())
    assert set(t.listing_id) == set(split["test_ids"])
    assert not set(split["train_ids"]) & set(split["test_ids"])
    assert abs(metrics(t.price, t.pred)["median_ape_pct"] - card["test_metrics"]["all"]["median_ape_pct"]) < 0.01


# ---------------------------------------------------------------- negotiation engine
@pytest.mark.parametrize("personality", ["stubborn", "friendly", "hurry"])
def test_negotiation_engine_invariants(personality):
    s = N.new_state(10_000_000, 9_000_000, personality, None, seed=1)
    floor = s["hidden"]["floor"]
    assert 0.7 * 10_000_000 <= floor < 10_000_000
    view = N.public_view(s)
    assert "hidden" not in view and floor not in view.values()
    offer, prev_counter = 8_200_000, s["counter"]
    while s["status"] in ("open", "final_offer"):
        d = N.apply_offer(s, offer)
        assert s["counter"] <= prev_counter                       # seller never raises the price
        assert s["counter"] >= floor or s["status"] == "deal"     # never counters below the hidden floor
        if s["status"] == "deal":
            assert d.deal_price >= floor
        prev_counter = s["counter"]
        offer = min(offer + 150_000, 10_000_000)
    r = N.score(s)
    assert r is not None and 0 <= r["score"] <= 100


def test_negotiation_lowball_walkaway_and_errors():
    s = N.new_state(10_000_000, 9_500_000, "stubborn", None, seed=2)
    statuses = [N.apply_offer(s, 5_000_000).action for _ in range(3)]
    assert statuses[-1] == "walk_away" and s["status"] == "walked_away"
    with pytest.raises(ValueError):
        N.apply_offer(s, 9_000_000)
    s2 = N.new_state(10_000_000, 9_500_000, "friendly", None, seed=3)
    with pytest.raises(ValueError):
        N.apply_offer(s2, 20_000_000)
    N.accept_counter(s2)
    assert s2["final_price"] == 10_000_000 and N.public_view(s2)["savings_vs_asking"] == 0


# ---------------------------------------------------------------- RBI city HPI + negotiation replay
def test_rbi_hpi_dataset_valid():
    from ml import hpi as H
    long = pd.read_csv(H.LONG_FILE, parse_dates=["quarter_start"])
    assert all(c["ok"] is True for c in H.validate(long))
    assert H.fiscal_quarter(pd.Timestamp("2022-04-01")) == "Q1:2022-23" and H.fiscal_quarter(pd.Timestamp("2026-01-01")) == "Q4:2025-26"
    bad = long.copy()
    bad.loc[bad.quarter.str.endswith("2022-23"), "index"] *= 1.2      # base year no longer averages 100
    with pytest.raises(ValueError):
        H.validate(bad)


def test_hpi_city_mapping_no_proxies():
    from services.hpi import get_hpi_service
    h = get_hpi_service()
    assert h.hpi_city("Noida") == "Gautam Buddha Nagar" and h.hpi_city("Secunderabad") == "Hyderabad"
    assert h.hpi_city("Gurgaon") is None and h.summary("Gurgaon")["available"] is False


def test_replay_rounds_and_no_hidden_data():
    s = N.new_state(10_000_000, 9_000_000, "friendly", None, seed=5)
    hist = [{"turn": 0, "buyer_offer": None, "seller_message": "hi", "seller_price": s["counter"], "action": "open", "coaching": ["open low"]}]
    with pytest.raises(ValueError):
        N.build_replay(s, hist)                                   # not finished yet
    for offer in [8_000_000, 8_400_000, 8_800_000, 9_200_000, 9_500_000]:
        d = N.apply_offer(s, offer)
        hist.append({"turn": s["turn"], "buyer_offer": offer, "seller_message": "m", "seller_price": d.counter, "action": d.action, "coaching": d.coaching})
        if s["status"] != "open":
            break
    if s["status"] == "open":
        d = N.accept_counter(s)
        hist.append({"turn": s["turn"], "buyer_offer": None, "seller_message": "ok", "seller_price": d.counter, "action": "accept", "coaching": d.coaching})
    rep = N.build_replay(s, hist)
    assert len(rep["rounds"]) == len(hist) and rep["rounds"][0]["what_happened"].startswith("The seller opened")
    assert all(r["what_happened"] and isinstance(r["coaching"], list) for r in rep["rounds"])
    assert rep["summary"]["savings_vs_asking"] == 10_000_000 - s["final_price"]
    assert rep["summary"]["seller_total_concession"] == rep["summary"]["savings_vs_asking"]
    assert "floor" not in json.dumps(rep) and str(int(s["hidden"]["floor"])) not in json.dumps(rep).replace(str(int(s["final_price"])), "")
