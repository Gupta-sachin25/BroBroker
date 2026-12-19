# BrokerZero API (v3)

Base path: `/api`. Live interactive docs: `/api/docs` (OpenAPI JSON at `/api/openapi.json`).
All prices are in INR. Errors use the FastAPI format `{"detail": ...}`: **422** for invalid input (including an unknown city), **404** when a resource is missing, **409** when an action is not allowed in the current negotiation state, and **503** when the AI provider is temporarily unavailable.

Legacy clients: every original BrokerZero endpoint keeps its path, now with an `/api` prefix (for example `/predict` becomes `/api/predict`). Its request body and response fields are unchanged. New fields were added alongside them.

## Valuation
| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | `{ok, reference_listings, model_version}` |
| GET | `/cities` | cities with listing counts |
| GET | `/localities?city=&min_listings=5` | localities in a city |
| POST | `/predict` | fair-price estimate + verdict (body below) |
| POST | `/report` | same body; returns a PDF report |
| GET | `/comparables?city&locality&sqft&bhk[&latitude&longitude&n]` | similar listings with reasons |
| GET | `/distribution?city[&locality&bins]` | ₹/sqft histogram and percentiles |
| GET | `/property-types?city[&locality]` | ₹/sqft by BHK and construction status |
| GET | `/price-trend?city` | snapshot medians (no dates exist in the data) |
| GET | `/price-history?city[&locality]` | official RBI House Price Index for the city (base 2022-23 = 100, quarterly from Q1:2022-23). 404 for cities RBI does not cover |
| GET | `/facts?city[&locality]` | grounding bundle |
| GET | `/search?q=` | locality type-ahead |
| GET | `/meta` | coverage, data type, model card, sources |
| POST | `/invest` | EMI / yield / scenario calculator (your assumptions only) |

### POST /predict
Request (required: `city`, `locality`, `sqft` 100–20000, `bhk` 1–10, `asking_price` > 1 lakh):
```json
{"city":"Bangalore","locality":"whitefield","sqft":1200,"bhk":2,"asking_price":8500000,"budget":9000000,
 "resale":1,"under_construction":0,"rera":0,"posted_by":"Owner","latitude":null,"longitude":null,
 "floor":null,"total_floors":null,"open_sides":null,"nearest_hospital_km":null,"nearest_park_km":null,
 "planned_development":"None","planned_distance_km":null}
```
Response:
- **Legacy fields:** `verdict`, `reasons`, `confidence`, `data_quality`, `market_position`, `valuation_date`, `comparable_records_in_locality`, `fair_price`, `fair_range` [low, high], `price_per_sqft`, `breakdown`, `negotiation` {opening_offer, target_price, walk_away_price, possible_saving}, `data_notes`.
- **New fields:**
  - `reliability` {label High/Medium/Low, basis, coverage_tier, typical_error_pct, interval, test_median_error_pct_for_tier, test_interval_coverage_pct_for_tier}
  - `comparable_basis` (strong/limited)
  - `main_factors` [{factor, effect_pct, direction}]
  - `locality_context`
  - `limitations`
  - `warnings`
  - `model_version`
  - `city_price_index` {available, hpi_city, latest_quarter, latest_index, yoy_change_pct, change_since_2022_23_pct, recent[last 8 quarters], source, note}: official RBI context shown next to the estimate. It is NOT applied to the estimate, because the listing data has no dates

How the range and reliability are calculated:
- `fair_range` is an 80% split-conformal prediction interval for the property's data-coverage tier. Its coverage was verified on held-out listings.
- `reliability.label` comes from the measured typical error of that tier, not from a made-up percentage.
- Floor, open-side, hospital and park adjustments in `breakdown.adjustments` are labelled `"type": "assumption"`.

## Models and monitoring
| GET | Path | Purpose |
|---|---|---|
| | `/models/current` | the loaded model version, its card (test metrics, intervals) and features |
| | `/models/registry` | all model versions, including the v2 backup |
| | `/models/evaluation` | full evaluation: CV, old vs new on the test set, segments, error analysis |
| | `/models/data-quality` | cleaning steps and counts, plus dataset versions |
| | `/models/drift` | drift of logged prediction requests vs training data (needs at least 200 requests) |

## AI property assistant
| Method | Path | Purpose |
|---|---|---|
| POST | `/assistant/chat` | JSON answer. Body `{"session_id"?: str, "message": str, "property"?: {city, locality, sqft, bhk, asking_price, budget, ...}}`. Returns `{session_id, reply, grounding, property, model}` |
| POST | `/assistant/chat/stream` | same body as server-sent events: first `{session_id, grounding}`, then `{delta}` chunks, then `{done, session_id}` (or `{error}`) |
| GET | `/assistant/sessions/{id}` | stored property context and messages |

How the assistant answers:
- Before each reply the backend retrieves the model valuation, comparable listings and locality statistics (`grounding`).
- The model is told to answer only from that data and to label each figure as verified listing data, a model estimate or an assumption.
- The `property` context is merged into the session, so follow-up questions keep the same property.

## Negotiation simulator
| Method | Path | Purpose |
|---|---|---|
| POST | `/negotiation/sessions` | start. Body `{"personality": "stubborn" \| "friendly" \| "hurry", "property": {..., "asking_price"}, "fair_price"?: number}`. If `fair_price` is omitted, the valuation model is used |
| POST | `/negotiation/sessions/{id}/offer` | `{"offer": number, "message": str}`. Returns the seller's reply, current seller price, coaching and status |
| POST | `/negotiation/sessions/{id}/accept` | accept the seller's current price |
| POST | `/negotiation/sessions/{id}/walk-away` | end without a deal |
| GET | `/negotiation/sessions/{id}`, `/negotiation/sessions` | saved sessions |
| GET | `/negotiation/sessions/{id}/replay` | finished negotiations only (409 while open). `rounds` [{round, action, buyer_offer, buyer_raise, seller_price_before, seller_price_after, seller_moved_by, offer_vs_fair_pct, offer_vs_asking_pct, gap_after, what_happened, coaching}], `summary` {opening_offer, final_price, savings, seller and buyer total concession, final_vs_fair_pct, biggest_seller_move_round, result}, `lessons` [{round, tip}] |

Response fields:
- `personality`, `asking_price`, `fair_price_estimate`, `current_seller_price`, `turn`, `max_turns`
- `status`: open / final_offer / deal / walked_away / buyer_walked
- `final_price`, `savings_vs_asking`, `savings_pct`
- `result` {score 0–100, grade, summary}
- `history` [{turn, buyer_offer, buyer_message, seller_message, seller_price, action, coaching}]

How the seller works:
- The seller's minimum acceptable price is created and checked only on the backend. It never appears in any response and is never sent to the LLM.
- Prices, acceptance, savings and score are calculated by fixed rules. The LLM only writes the seller's words, and a fixed message is used if the LLM is unavailable.


---
## v3.1 additions (all under `/api`)

### `/predict` consistency fields (backward compatible)
`model_estimate` (ML only, = `breakdown.base_model_price`), `model_range` [low, high], `model_price_per_sqft`, `adjusted_estimate` (= `fair_price`), `adjustment_total_pct`, `verdict_basis` ("model_estimate"), `verdict_if_assumptions_hold`, `unusual_asking_price` (bool). `verdict`, `market_position` and `negotiation` are based on the MODEL estimate. `fair_price`, `fair_range`, `price_per_sqft` keep the adjusted values.
Verdict rule: **Buy** asking <= model estimate x 1.03 and within budget; **Negotiate** asking inside the model's 80% range (or over budget by <= 10%); **Walk away** above the range or > 10% over budget. Asking < 40% or > 250% of the estimate adds a data-entry warning.

### Location and comparison
| Endpoint | Purpose |
|---|---|
| `GET /amenities?latitude&longitude&radius_km=2` | OpenStreetMap places (schools, hospitals, parks, transit, shopping) with straight-line distances. `{available:false, reason}` if Overpass is unreachable. Cached 24 h. |
| `POST /compare` `{properties:[PredictIn x2-3]}` | Model estimate, range, unit rate, position, data quality per property + `ranges_overlap` + `how_to_read` |
| `GET /heatmap?city&min_listings=15` | Locality median asking Rs/sq ft, listing count, centroid and band 1-5 (snapshot, no dates) |
| `GET /locality-score?city&locality[&latitude&longitude]` | `score` only if all 6 inputs exist, else `null` + `missing_inputs`; formula disclosed |

### Accounts (JWT bearer token in `Authorization: Bearer <token>`)
| Endpoint | Purpose |
|---|---|
| `POST /auth/register` `{email,password>=8,name?}` / `POST /auth/login` | returns `{token,user}` |
| `GET /me` | current user |
| `POST /saved` `{inputs:PredictIn,label?}` | runs `/predict` and stores inputs + result + model_version |
| `GET /saved`, `DELETE /saved/{id}` | list / delete own saved properties |
| `GET/PUT /alerts` `{estimate_change_5pct,new_comparables,monthly_summary}` | opt-in preferences only |
| `GET/PUT /checklist/{saved_id}` `{items:{key:bool}}` | home-buying checklist progress (keys in the GET response) |

### No-LLM behaviour
`POST /assistant/chat` returns `model:"data-only"` with an answer built from backend data when no LLM key is set or the provider fails. The negotiation seller uses template replies (`message_source:"template"`).
