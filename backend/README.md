# BrokerZero backend: price model, AI assistant, negotiation engine

FastAPI + MongoDB backend. All ML code is in `backend/ml/`, the runtime services are in `backend/services/`, and the HTTP routes are in `backend/routers/`.
Interactive API docs are at **`/api/docs`** (Swagger) and `/api/redoc`. The frontend is not part of this work and was not modified.

## Layout
```
backend/
  server.py                 FastAPI app; mounts routers under /api; loads the price model once at start-up
  routers/valuation.py      legacy BrokerZero endpoints (/predict, /cities, ... /report) + /models/* monitoring
  routers/ai.py             /assistant/*  and  /negotiation/*
  routers/extras.py         /amenities /compare /heatmap /locality-score
  routers/accounts.py       /auth/* /me /saved /alerts /checklist/*
  services/valuation.py     model loading (v3, or the v2 legacy backup), prediction, ranges, reliability, factors
  services/market.py        comparables, distributions, facts (verified listing data)
  services/assistant.py     retrieval/grounding + system prompt for the AI assistant
  services/negotiation.py   deterministic seller engine (hidden floor, counters, savings, score)
  services/llm.py           configurable LLM wrapper (OpenAI by default; Gemini/Anthropic via env)
  models/                   Pydantic request/response models
  ml/
    config.py               paths + cleaning thresholds
    data_pipeline.py        validation, standardisation, de-duplication, coordinate repair, outlier investigation, versioning
    features.py             leak-free features (out-of-fold locality stats, neighbour stats, locality-name tokens)
    models.py               model wrapper + data-coverage tiers (importable for unpickling)
    legacy_recipe.py        the v2 recipe reproduced, for a fair old-vs-new comparison
    train.py                split, cross-validated model comparison + tuning, test evaluation, conformal intervals, promotion gate
    metrics.py              R², MAE, RMSE, median/mean APE, within 10/20/30%, segment tables
    hpi.py                  official RBI city House Price Index: fetch, validate (base year = 100, 18 cities, no gaps), version
    monitoring.py           data-drift report (PSI, city mix) for logged prediction requests
    report.py               renders reports/MODEL_REPORT.md from the measured JSON
    data/raw/               original dataset (brokerzero_improved_v2.csv, as delivered)
    data/processed/         cleaned dataset (brokerzero_clean_v3.csv.gz) + saved train/test split
    data/dataset_registry.json   dataset versions (sha256 of raw + clean), sources, pipeline
    artifacts/              brokerzero_model_v3.joblib, model_card_v3.json, model_registry.json
    reports/                data_quality_report.json, evaluation_report_v3.json, MODEL_REPORT.md, test_predictions_v3.csv
    legacy/                 original v2 API, model (backup), scripts, docs (unchanged)
  tests/test_ml_unit.py     pipeline / leakage / artifact / negotiation-engine tests (in-process)
  tests/test_api.py         live API tests (prediction, validation, assistant, negotiation, hidden-floor checks)
```

## Run
```bash
cd /app/backend
pip install -r requirements.txt
cp .env.example .env            # fill in MONGO_URL etc.; EMERGENT_LLM_KEY is injected automatically on Emergent
uvicorn server:app --host 0.0.0.0 --port 8001
# open http://localhost:8001/api/docs
```

## Rebuild data and retrain (reproducible)
```bash
cd /app/backend
python -m ml.data_pipeline      # clean + version the dataset           (~5 s)
python -m ml.train              # full model comparison, test, artifact (~11 min on 16 cores)
python -m ml.train --quick      # fewer candidates, 1 CV seed           (~2 min)
python -m ml.report             # regenerate reports/MODEL_REPORT.md
python -m ml.hpi                # refresh the RBI city price index (or --file <csv downloaded from RBI DBIE>)
sudo supervisorctl restart backend   # load the new model
```
For a new dataset: put the CSV in `ml/data/raw/` and run `python -m ml.data_pipeline --raw ml/data/raw/<file>.csv`.
`validate_schema` rejects files with missing columns, non-numeric values, synthetic rows or an unknown `source`. Each source must be registered in `PRICE_TYPE_BY_SOURCE` with its price type, so asking prices and transaction prices are never mixed silently.
`train.py` writes the new model as `brokerzero_model_v3.joblib` **only** if it beats the legacy recipe on the untouched test set. Otherwise it is saved as `*_not_promoted.joblib`. The v2 model in `ml/legacy/` is never deleted. Set `PRICE_MODEL=legacy` to serve the backup.

## Tests
```bash
cd /app/backend && python -m pytest tests/test_ml_unit.py tests/test_api.py -q
```

## Environment variables
See `.env.example`: `MONGO_URL`, `DB_NAME`, `CORS_ORIGINS`, `EMERGENT_LLM_KEY` (never logged or returned), `LLM_PROVIDER`, `LLM_MODEL`, `PRICE_MODEL`.

## Honest limits
Asking prices only (not registered sales), no listing dates, locality-level coordinates, no property-type, age, floor or furnishing fields.
Typical error is about 11–13% where a locality has comparable listings and about 18–20% for unseen or sparse localities (see `ml/reports/MODEL_REPORT.md`).
Estimates are not official valuations.
