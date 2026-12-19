# BrokerZero SPEC

Indian property price estimation + buyer assistance. This job is backend/ML only. The frontend is the untouched template starter page; the user forbade frontend changes.

## Data
- Raw file: `backend/ml/data/raw/brokerzero_improved_v2.csv` (57,135 real listings, asking prices). Source B (Kaggle challenge, 28,216 rows with coordinates) trains the model. Source A (metro, 28,919 rows) is supplementary only.
- Clean file: `backend/ml/data/processed/brokerzero_clean_v3.csv.gz`, built by `python -m ml.data_pipeline`. 27,244 training-eligible rows.

## Price model
- v3: LightGBM Huber on log(price/sqft), loaded from `ml/artifacts/brokerzero_model_v3.joblib`. The v2 backup is in `ml/legacy/`.
- Test metrics: median error 15.5% (legacy 17.2%), within 20% 61.4%.
- Reliability tiers: strong_locality / some_locality give High, nearby_only gives Medium, sparse gives Low.

## API
All endpoints are under `/api`; see `backend/API_DOCS.md`.
- Valuation: `/predict`, `/cities`, `/localities`, `/comparables`, `/distribution`, `/property-types`, `/facts`, `/search`, `/meta`, `/invest`, `/report`, `/price-history`
- Models: `/models/current`, `/models/registry`, `/models/evaluation`, `/models/data-quality`, `/models/drift`
- AI: `/assistant/chat`, `/assistant/chat/stream`, `/assistant/sessions/{id}`, `/negotiation/sessions[/{id}[/offer|/accept|/walk-away]]`

## RBI city price index
`ml/data/external/rbi_city_hpi_2022base.csv` (refresh with `python -m ml.hpi`). Served in `/predict.city_price_index`, `/price-history` and the assistant grounding. Context only; never applied to estimates.

## Negotiation replay
`GET /api/negotiation/sessions/{id}/replay` returns 409 while a negotiation is open. Built by fixed rules from the stored history; no hidden data.

## Mongo collections
- `assistant_sessions` {id, property, messages}
- `negotiation_sessions` {id, property, state (state.hidden.floor is NEVER returned), history}
- `prediction_logs` {ts, city, locality, sqft, bhk, tier, fair_price, model_version}

## LLM
OpenAI `gpt-5.4` via EMERGENT_LLM_KEY. Override with `LLM_PROVIDER` / `LLM_MODEL`.

## Auth
None (no login requested). Sessions are keyed by uuid4.

## Sample property for tests
Bangalore / whitefield / 1200 sqft / 2 BHK / asking 85 lakh: fair ≈ ₹66 lakh, High reliability.

## Frontend screens (Prompts 1-3)
Home, Valuation, Invest (/invest), Market (/market), Advanced (/advanced), Map (/map, Leaflet+OSM), Compare, AI assistant, Negotiate, Saved, Checklist (/checklist?id=), About. Frontend only calls /api; backend unchanged.
