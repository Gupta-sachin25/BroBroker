# BrokerZero: final status report

Test run: `python -m pytest tests/test_ml_unit.py tests/test_api.py` gives **38 passed**. Metrics come from `ml/reports/MODEL_REPORT.md` (untouched test set of 7,015 listings).

## Completed and tested
| Feature | Files | Tests / evidence |
|---|---|---|
| Improved price model (LightGBM, Huber loss, log ₹/sqft target, 38 leak-free features) | `ml/train.py`, `ml/features.py`, `ml/models.py`, `ml/artifacts/brokerzero_model_v3.joblib` | Same untouched test set: median error **15.5% vs 17.2%** (legacy recipe re-trained on the same split), within 20% **61.4% vs 56.0%**, within 30% 77.6% vs 72.5%, R² 0.795 vs 0.781. Unseen localities: 18.5% vs 21.0%. Known localities: 12.2% vs 13.4%. Mumbai: 14.8% vs 24.1%. `test_model_card_and_registry`, `test_unseen_test_records_metrics_reproducible` |
| Old vs new comparison report | `ml/reports/MODEL_REPORT.md`, `ml/reports/evaluation_report_v3.json`, `ml/legacy_recipe.py` | Generated from measured outputs (`python -m ml.report`) |
| Validation strategy | `ml/train.py` | Fixed saved split (`data/processed/split_v3.json`): 15% of localities held out plus 15% near-duplicate unit groups. 3-seed repeated group CV inside the training data for selection and tuning. Train and test overlap checked in tests |
| Multiple algorithms + tuning | `ml/train.py` | 15 candidates (HistGB ×3 losses/targets + 3 tuned, LightGBM ×3 + 3 tuned, RandomForest, ExtraTrees, GradientBoosting), plus an ensemble check |
| Prediction ranges + reliability | `services/valuation.py`, `ml/train.py` | Split-conformal 80% intervals per data-coverage tier. Test coverage 79.0–82.1%. Labels come from measured tier error. `test_predict_various` |
| Per-prediction factors, limitations, strong/limited comparables flag | `services/valuation.py` | LightGBM feature contributions grouped into plain factors. `test_predict_various`, `test_predict_unseen_locality_is_limited` |
| Data cleaning, standardisation and versioning | `ml/data_pipeline.py`, `ml/data/dataset_registry.json`, `ml/reports/data_quality_report.json` | Fixed 3,963 far-off and 4,611 city-level geocodes. Reassigned 3,798 'Maharashtra-other' rows. Flagged 1,398 duplicates and 968 suspicious outliers; kept 64 premium listings. `test_clean_*`, `test_validate_schema_rejects_bad_inputs` |
| Leakage control | `ml/features.py` | Legacy full-data neighbour columns dropped. Out-of-fold locality stats. `test_oof_features_do_not_see_own_price` |
| Retraining pipeline | `ml/data_pipeline.py`, `ml/train.py` | Full run executed (673 s). Promotion gate in place. `test_retraining_pipeline_small` |
| API integration (legacy endpoints kept + model endpoints), input validation, errors, model loaded once | `server.py`, `routers/valuation.py`, `models/valuation.py` | `test_health_and_model_loaded`, `test_predict_invalid_inputs`, `test_market_endpoints` (including the PDF), `test_model_endpoints` |
| AI property assistant (OpenAI GPT via Emergent key, provider configurable) | `services/assistant.py`, `services/llm.py`, `routers/ai.py` | `test_assistant_grounded_multi_turn`. Manual review: replies quote the model's fair price, range, reliability and comparables, and state that amenity/legal data is unavailable |
| Seller negotiation engine (3 personalities, counters, coaching, savings, score, saved sessions) | `services/negotiation.py`, `routers/ai.py` | `test_negotiation_engine_invariants` (×3), `test_negotiation_lowball_walkaway_and_errors`, `test_negotiation_multi_turn_hidden_floor` (scans every response for hidden data) |
| Monitoring | `ml/monitoring.py`, `/api/models/drift` | Every prediction logged without personal data. Drift (PSI, city mix) reported once 200+ requests exist; returns `insufficient_data` before that |
| Official RBI city price index next to each estimate (`/predict` → `city_price_index`, `/price-history`, assistant grounding) | `ml/hpi.py`, `services/hpi.py`, `ml/data/external/`, `routers/valuation.py` | 18 cities, Q1:2022-23 to Q1:2026-27. Every city's base year averages 100.0. Stored with source, licence (CC BY 4.0, compiled from RBI DBIE report 688) and sha256. `test_rbi_hpi_dataset_valid`, `test_hpi_city_mapping_no_proxies`, `test_price_history_official_index`, `test_predict_includes_city_index` |
| Negotiation replay, round by round with coaching | `services/negotiation.py` (`build_replay`), `routers/ai.py`, `models/ai.py` | `test_replay_rounds_and_no_hidden_data`, `test_negotiation_replay` (409 while open, no hidden data) |
| Requirements, env example, API docs, README | `requirements.txt`, `.env.example`, `API_DOCS.md`, `README.md`, `/api/docs` | |

## Partially completed
- **Data drift monitoring**: implemented, but it cannot report real drift until enough live prediction requests are logged.
- **City price history**: city-level only. RBI publishes no locality series, and the undated listing data cannot be anchored to a quarter, so no locality ₹/sqft history is derived. RBI covers 14 of the dataset's cities (70.5% of listings, including Mumbai, Bangalore, Pune, Noida, Kolkata, Chennai). Other cities, e.g. Gurgaon, show `available: false`. The values were checked for internal consistency; RBI's own PDF could not be downloaded from this server to cross-check individual numbers.
- **Unseen-locality accuracy**: improved (21.0% to 18.5% typical error). R² and RMSE on unseen localities are slightly worse than legacy (0.72 vs 0.74), driven by a few extreme listings. This is reported openly in `MODEL_REPORT.md`.

## Not completed, with reasons
- **Time-based validation**: the source files have no listing dates.
- **XGBoost / CatBoost**: not installed, to avoid extra dependencies. LightGBM (the same family) was evaluated and selected.
- **Features for property type, floor, age, furnishing, condition, nearby facilities**: not present in the data. Floor and facility effects remain labelled assumptions.
- **Source A (metro listings) in training**: incompatible fields (no RERA, status or posted-by, half without coordinates) and a different collection. Kept as a separate supplementary dataset.
- **Raw Kaggle files**: not in the package, so the original lakh-to-rupee and lat/lon-swap conversions could not be re-verified. Only the processed CSV was audited.
- **Frontend**: out of scope by instruction. No frontend files were modified.


---
## v3.1 update (backend completion pass)
Tests: `tests/test_extras.py` (10) + original `tests/test_api.py` (23) = 33 passed against a local server with an in-memory MongoDB substitute and no LLM key; `tests/test_ml_unit.py` 15 passed. The price model was NOT retrained or changed.

| Change | Files | Evidence |
|---|---|---|
| Model-only vs adjusted estimate; verdict, market position and negotiation numbers from the model estimate; `verdict_if_assumptions_hold`; unusual-asking-price warning | `services/valuation.py`, `routers/ai.py`, `services/assistant.py` | `test_predict_model_vs_adjusted_consistency`, `test_verdict_rules`, `test_unusual_asking_price_warning` |
| LLM fallback: direct Gemini/OpenAI over HTTP; no key = data-only assistant answers and template seller | `services/llm.py`, `services/assistant.py`, `routers/ai.py` | `test_assistant_answers_without_crashing` |
| `/amenities` (OpenStreetMap, cached, never fabricates), `/compare`, `/heatmap`, `/locality-score` | `routers/extras.py` | `test_compare`, `test_heatmap`, `test_amenities_never_crashes_and_never_fabricates`, `test_locality_score_null_when_inputs_missing` |
| Register/login (JWT + bcrypt), saved properties, alerts, checklist | `routers/accounts.py`, `lib/db.py` | `test_accounts_saved_alerts_checklist` |
| Cleaner requirements, tidy model registry, new `.env.example`, CORS origins from env | `requirements.txt`, `ml/artifacts/model_registry.json`, `.env.example`, `server.py` | |

Not verified here: live OpenStreetMap results (the test sandbox blocks Overpass; only the graceful-failure path was exercised), real LLM replies, and a real MongoDB (tests used an in-memory substitute).
