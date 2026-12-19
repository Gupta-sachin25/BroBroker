# BrokerZero: handoff brief (paste this into a new AI agent conversation)

## 1. The project
**BrokerZero** is an AI property advisor with no commission, for Indian home buyers. The buyer enters city, locality, size, BHK, asking price and budget. It estimates a fair price range and returns a verdict (**Buy / Negotiate / Walk away**) with reasons. Then the buyer practises the deal against an AI seller.
- One-liner: "An AI broker that tells you if a property is worth buying, what price to pay, and how to negotiate for it."
- Goal: win a hackathon. The website must be built with **Emergent (emergent.sh)**, which is mandatory.
- My honest rating of the idea so far: about 7.5/10, reaching 9/10 if (1) the negotiation simulator is the star, (2) accuracy is measured and reported honestly, (3) the demo is polished, (4) limits are stated openly.

## 2. Decisions made
- Two layers: (a) ML base price model from listing data; (b) editable rule-based adjustments for floor, open sides, nearby hospital/park and planned developments (hospital/park/metro). The adjustments are **assumptions**, not learned, because the real data lacks those columns. Label them as such.
- Always show a price **range** plus a **confidence label** (High / Medium / Low), never one exact price.
- Verdict rule: asking price within or below fair price (≤ ~5% above) = Buy; up to ~30% above = Negotiate; further above, or over 10% above budget = Walk away.
- Negotiation simulator: LLM seller with a hidden minimum price, personalities (stubborn / friendly / in a hurry), a pressure moment, and an end score with ₹ saved and coaching tips.
- Price history: the data has **no dates**, so only a city/locality snapshot can be shown. City-level time series would need RBI HPI or NHB RESIDEX data (not downloaded; only identified).
- Disclaimer to show everywhere: estimate from asking prices in public data; not a valuation or legal advice.

## 3. Data (all real except one test file)
- **Source A** (user uploaded `archive.zip`): Kaggle "Housing Prices in Metropolitan Areas of India". Six CSVs (Bangalore, Chennai, Delhi, Hyderabad, Kolkata, Mumbai), 32,963 rows. Columns: Price (₹), Area, Location, No. of Bedrooms, Resale, 35 amenity flags (value 9 = missing). **No coordinates**.
- **Source B** (user uploaded `archive_1.zip`): Kaggle "House Price Prediction Challenge": `train.csv` (29,451 labelled rows, ~250 cities), `test.csv` (no prices, unused), `sample_submission.csv`. Price in lakhs, ADDRESS "Locality,City", RERA, resale, under construction, posted by, lat/long. **The LATITUDE and LONGITUDE columns are swapped** (fixed). "Lalitpur" and "Maharashtra" labels are not real cities (grouped as `Maharashtra-other`).
- **Final dataset** `brokerzero_improved.csv`: 57,135 real rows (28,216 from B + 28,919 from A), `is_synthetic = 0`. Columns include source, city, locality, lat/long, sqft, bhk, resale, under_construction, ready_to_move, rera, posted_by, amenity flags (A only), price (₹), price_per_sqft, locality_listing_count, confidence, locality_key, locality_model, city_model, coords_source, dist_center_km, nbr_* neighbour-price features. 15,145 of A's rows got approximate coordinates from B's locality centroids (`coords_source`).
- **Synthetic file** `brokerzero_synthetic_housing.csv` (36,000 rows, `is_synthetic = 1`) was only for pipeline and app testing before real data arrived. Do NOT use it for accuracy claims.
- Other useful public sources (not downloaded): RBI House Price Index (data.rbi.org.in DBIE, 18 cities, quarterly, base 2022-23), NHB RESIDEX on Dataful (city-wise HPI 2013-2026), OpenStreetMap Overpass API for hospitals/parks, Nominatim for geocoding.

## 4. Modelling and honest results
- Cleaning: dedupe, sizes 250-8,000 sq ft, trim extreme price per sq ft, fix swapped lat/lon, convert lakhs to rupees, group rare localities (<10 listings) as "other".
- Features: city, locality (target-encoded), sqft, bhk, resale/under-construction/rera, lat/long, distance to city centre, **neighbour features** (median and weighted mean log price/sq ft of nearest 30 listings within 25 km, excluding the same locality, plus spread and distances).
- Model: HistGradientBoosting (absolute-error loss), target = log(price), trained on **source B only**.
- Test: split **by locality** (unseen localities), the honest test. **R² ≈ 0.75, typical error ≈ 21%, 49% of predictions within 20%, 65% within 30%** (v2 model). Fair range = prediction × 0.69 to × 1.70 (covers 80%). Version 1 was R² 0.71 / 22%.
- By city (unseen localities, v2): Bangalore error 17-18%; Pune 15%; Chennai 17%; Noida 19%; Mumbai 25%; Maharashtra-other 36%.
- v2 tried: multi-scale neighbour features (k=10/30/100, 1/3/10 km radii, same-BHK, size-adjusted), tuned HistGradientBoosting, LightGBM and ensembles. The plain HistGradientBoosting (absolute-error loss) with the richer features won; ensembles did not help.
- Earlier numbers to ignore: a random split gave R² 0.83 for B (inflated because the same project appears in train and test). Source A alone is poor (R² ≈ 0.1-0.3, no coordinates). Adding A to the model did not help.
- Ideas not done yet: geocode A's localities with Nominatim; add OpenStreetMap distances (hospital, park, metro, school); LightGBM/CatBoost tuning and ensembles; fresher listing data; real locality history from dated listings.

## 5. Files to carry into the new conversation
| File | Purpose |
|---|---|
| `brokerzero_improved_v2.csv` | Final 57,135-row real dataset with v2 neighbour features (CURRENT) |
| `brokerzero_final_model_v2.joblib` | Trained B-only v2 model, scikit-learn 1.9.1 (CURRENT) |
| `final_model2.py` + `nbr.py` | Rebuilds features, tests and saves the v2 model (edit the /home/claude paths) |
| `api.py` + `nbr.py` + `requirements.txt` | FastAPI service: `/cities`, `/localities`, `/price-trend`, `/predict` (needs the v2 model and v2 CSV in the same folder) |
| `brokerzero_improved.csv`, `brokerzero_final_model.joblib`, `final_model.py` | Version 1 (superseded) |
| `emergent_prompt.md` | Full prompt to paste into Emergent to build the website |
| `brokerzero_b_primary.csv`, `build_b_primary.py` | Intermediate dataset and its build script |
| `brokerzero_combined_real.csv`, `build_combined.py` | Earlier combined version (superseded) |
| `brokerzero_real_housing_clean.csv`, `prep_train.py` | Source A cleaned (earlier step) |
| `brokerzero_synthetic_housing.csv`, `make_data.py` | Synthetic test data (not for accuracy claims) |
| Original uploads: `archive.zip` (A), `archive_1.zip` (B) | Raw data |

## 6. Website plan (built in Emergent)
Pages: Home; Check property form (city, locality, size, BHK, asking price, budget, resale, optional floor, total floors, open sides, hospital/park distance, planned development, map pin); Result (verdict badge, fair range bar, confidence, reasons, price breakdown, locality comparison chart, negotiation numbers); Negotiation chat with AI seller (personalities, hidden minimum, pressure moment, end score and tips); Buying checklist (RERA, title, encumbrance, dues, loan, etc.); About / Data & Limits.
Deploy path: host `api.py` (for example on Render: `uvicorn api:app --host 0.0.0.0 --port 8000`), set `PRICE_API_URL` in Emergent, paste the prompt, test the sample property.

## 7. Pitch points
Start with a story ("a buyer overpaid ₹8 lakh because they didn't know the fair price"). Live demo of one real listing in under 3 minutes. Show test accuracy against a simple baseline, how adjustments work, and limits. Roadmap: geocode all localities, OpenStreetMap amenity distances, monthly listing snapshots for true locality history, learned adjustments, legal and RERA checks, more cities.

## 8. Things the next agent must not get wrong
- Do not claim 85% accuracy or "real" results from the synthetic file.
- Report the locality-held-out accuracy (R² ≈ 0.75, ~21% error), not the random-split number.
- Floor, open-side, park and hospital effects are assumptions.
- The price-trend chart is a snapshot because the data has no dates.
- Scraping listing sites may violate their terms; check before using fresh data.
- User context: free Claude plan, based in India (IST), first-time builder; prefers short, step-by-step answers.

## 9. Update: product blueprint PDF (final release)
- The user supplied "BrokerZero Product Design and Feature Blueprint" (6 pages): dark navy header, light background, blue accents; nav Home, Valuation, Market analytics, Map, Compare, AI assistant; features: search and filters, ML estimate with range and data-quality, comparable properties with reasons, market analytics (trend, locality comparison, distribution, property type, appreciation, rental yield), interactive map with amenity layers, location score, investment calculator, grounded AI assistant, saved properties and alerts, PDF report. Rule: never present an estimate as an official valuation; label asking prices, registered transactions, model estimates and scenarios separately; never invent confidence scores, amenities, legal status or appreciation.
- New API endpoints (all tested from a clean folder): /meta, /search, /comparables, /distribution, /property-types, /facts, /invest, /report (PDF), plus /predict fields data_quality, market_position, valuation_date. /price-history needs an RBI/NHB city index file (city_hpi.csv).
- Design: 9 screens on the canvas "BrokerZero website screens" (Home, Valuation, Market analytics, Map, Compare, Investment calculator, AI assistant, Saved and PDF report, Negotiation practice), built with real values from the API.
- Prompt: docs/emergent_prompt_v2.md. Presentation: docs/presentation_pack.md. Package: BrokerZero_final.zip (see README.md).
- Metrics (held-out by locality, re-measured): R2 0.75, median error 20.9%, MAE about Rs 27.8 lakh, 48% within 20%, 65% within 30%. Per-city table in data/model_error_by_city.csv.
- Not done / needs the user: map amenities load live from OpenStreetMap inside the Emergent app (untested here); city history needs the RBI/NHB file; no registered-transaction data; no dated listings; Slides deck not yet built (outline in presentation_pack.md).
