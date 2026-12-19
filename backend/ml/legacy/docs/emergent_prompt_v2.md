# Paste everything below into Emergent as your first prompt

Build a complete responsive web app called **BrokerZero: Real Estate Price Intelligence**. It must feel like a property search product + a financial analytics dashboard + a location tool: clean, calm, trustworthy, data-rich.

## Product promise and one hard rule
Help buyers understand a property's estimated value, compare it with the local market, and make a more informed decision.
**Hard rule:** never present an estimate as an official valuation or a guaranteed sale price. Always label separately: *Listing price (asking)*, *Registered transaction* (we have none), *Model estimate*, and *Scenario (user assumptions)*. Never invent confidence scores, amenities, legal status, or future appreciation. If data is missing, say so.

## Visual design
- Dark navy header (#0B1B3A), light page background (#F4F6FA), white cards with 1px #DDE3EE borders and 14px radius, restrained blue accent (#2563EB), Inter font.
- Status colours (all pass contrast): green badge #DCFCE7/#166534, amber #FEF3C7/#92400E, red #FEE2E2/#991B1B, info #E0E9FF/#1E3A8A.
- Indian number format: ₹71.6 L, ₹1.22 Cr, ₹5,969 / sq ft.
- Every chart: clear title, unit, period/scope, source note, one-sentence "what this means". Never let decoration hide data.
- Mobile-first cards, 44px touch targets, labelled inputs, visible focus, charts with text alternatives.
- Navigation (top): **Home · Valuation · Market analytics · Map · Compare · AI assistant**, plus secondary links **Negotiate · Saved · Log in**.
- Footer on every page: "Data: asking prices from public listing datasets. No registered-transaction prices. Not an official valuation. Title, RERA and legal status are not verified." + link to a Data & Limits page.

## Backend I already have (do NOT recompute prices)
Base URL in env var `PRICE_API_URL` (default `http://localhost:8000`). All JSON.
| Endpoint | Use |
|---|---|
| `GET /meta` | Trust cues: coverage (cities, localities, listings), price type, model metrics, sources |
| `GET /search?q=` | Type-ahead: `[{label, city, locality, listings}]` |
| `GET /cities`, `GET /localities?city=` | Dropdown data |
| `POST /predict` | Estimate + verdict (see fields below) |
| `GET /comparables?city&locality&sqft&bhk[&latitude&longitude]` | Similar listings with `why_similar` |
| `GET /distribution?city[&locality]` | Histogram bins, quartiles, outliers, record count |
| `GET /property-types?city[&locality]` | Median price/sq ft grouped by BHK (data has no flat/plot/villa field) |
| `GET /price-trend?city` | Locality comparison (median price/sq ft + listing counts) |
| `GET /price-history?city[&locality]` | City index (official) + estimated locality line; may return 404 if the index file is not loaded: then show "History needs the city index file" |
| `POST /invest` | EMI, upfront cost, yields, scenarios (pure calculator on user assumptions) |
| `GET /facts?city[&locality]` | Grounding data for the AI assistant |
| `POST /report` | Returns a PDF; trigger a download |

`POST /predict` body: `city, locality, sqft, bhk, asking_price, budget?, latitude?, longitude?, resale, under_construction, rera, posted_by, floor?, total_floors?, open_sides?, nearest_hospital_km?, nearest_park_km?, planned_development (None|Hospital|Park|Metro), planned_distance_km?`. Omit empty optionals.
Response: `verdict (Buy|Negotiate|Walk away), reasons[], confidence, data_quality (Good|Fair|Limited), market_position (Below market|Fair|Above market), valuation_date, comparable_records_in_locality, fair_price, fair_range[low,high], price_per_sqft, breakdown{base_model_price, adjustments[{factor,pct}], final_fair_price, possible_future_upside_pct}, negotiation{opening_offer,target_price,walk_away_price,possible_saving}, data_notes{coordinates_from, listings_in_locality, disclaimer}`.

## Search experience: make features visible DURING and AFTER search
1. **Home hero search panel**: one input "Locality, city or PIN code" with **type-ahead** from `/search` (debounce 250 ms, min 2 characters). Each suggestion shows the label and a chip "220 listings" and a data-quality hint (50+ listings = Good, 15–49 = Fair, under 15 = Limited). Fields next to it: Property type (Apartment/flat default; others disabled with tooltip "not in our data yet"), Area (sq ft), Bedrooms, and **Estimate price**.
2. While typing, show a small preview panel under the input for the highlighted locality: median asking price per sq ft, listing count, and a mini histogram (from `/distribution`). This gives instant value before submitting.
3. On submit show a **staged progress** (skeleton cards + messages): "Finding comparable listings…", "Running the price model…", "Checking locality statistics…". Do not block the page; fill each card as its call returns (call `/predict`, `/comparables`, `/distribution`, `/property-types`, `/price-trend` in parallel).
4. **Results page order** (top to bottom), updating live when the user changes any filter:
   - Summary card: **Estimated value** (large), **Low–high range**, **Unit rate**, **Data quality** with a "Why?" popover (listing count in locality, where coordinates came from, typical model error), valuation date, a "Model estimate" badge.
   - Position bar: Below market / Fair / Above market with the asking price marker, plus the verdict badge and 2–3 reasons.
   - Evidence: **Comparable properties** table (locality, area, BHK, price, price/sq ft, `why_similar`, a "Listing (asking price)" tag, "Showing 5 of N candidates"), **Why this estimate** (base price → each adjustment → final; label adjustments "assumptions based on market norms"; show `possible_future_upside_pct` separately and not added), **Price distribution** histogram, **Locality comparison** bars, **Property-type (BHK) grouped bars**, **Historical trend** (see below), **Appreciation KPI** (RBI all-India +5.5% year on year, Q2 2026-27, labelled "past change, not a forecast"), **Rental yield** panel (rent needed for 2/3/4/5% gross yield).
   - Actions: Save estimate, Add to compare, Download PDF (`/report`), Practise negotiation, Open on map.
5. **Filters** (left drawer on desktop, bottom sheet on mobile): city, locality, BHK, area range, budget, resale/under construction, RERA, floor, open sides. Changing a filter re-runs the calls and shows a subtle "Updated" tag.
6. **Empty / error states**: unknown locality (suggest nearest from `/search`), fewer than 15 listings (show "Limited data" and widen to city level with a clear label), API down (friendly message + retry), missing history (see above). Never show a confidence score when data cannot support one; show "Limited".

## Pages
1. **Home**: hero search (above), quick insight cards (Recent searches from local storage, Popular localities from `/price-trend` for the last-used city, Market snapshot: RBI HPI 120.5, +5.5% y/y, Q2 2026-27, source RBI), trust strip from `/meta` ("252 cities · 6,394 localities · 28,216 listings", "Asking prices, not transactions", "Typical error about 21% on unseen localities", "No listing dates in the data").
2. **Valuation**: the results page above.
3. **Market analytics**: six charts (trend, locality comparison, distribution, property type, appreciation, rental yield) for the chosen city/locality with the standard chart format.
   - Trend chart: call `/price-history`. If it works, draw the **official city index as a solid line** and the **estimated locality ₹/sq ft as a dashed line** labelled "Estimate". If it returns 404, draw the RBI all-India points (Q1 2025-26 113.4, Q2 2025-26 112.7, Q3 2025-26 115.6, Q2 2026-27 120.5, base 2022-23 = 100) with a note that Q4 2025-26 and Q1 2026-27 are not shown, and label it "all-India, not this locality".
4. **Map**: Leaflet + OpenStreetMap tiles (add attribution). Main pin = property (user can drag to refine; send the new latitude/longitude to `/predict` and show "estimate refined with your pin"). Layer toggles: Schools, Hospitals, Parks, Metro/bus, Shopping. Load places live from the **OpenStreetMap Overpass API** from the browser (radius 2 km, cache per location) and list name + straight-line distance; label distances "approximate". Never fabricate places: if Overpass fails, show "Nearby places unavailable right now". A small **locality summary** card sits beside the map (median ₹/sq ft, listing count). Show the **convenience score** only if all its disclosed inputs (transit, schools, hospitals, parks, affordability, data coverage) are available; otherwise show "Needs live places" and list the inputs. Feed the nearest hospital and park distances into the estimate form with a "Use these distances" button.
5. **Compare**: up to 3 saved properties side by side (area, BHK, asking price, estimated value, range, unit rate, market position, data quality, listings in locality), with a "How to read this" note that overlapping ranges mean differences may not be meaningful.
6. **Investment calculator**: inputs (price, down payment %, interest, tenure, stamp duty %, registration %, other upfront, monthly rent, maintenance %, property tax, target gross yield, holding years, three editable appreciation scenarios). Call `/invest`. Show EMI, upfront cost, gross/net yield, rent needed for target yield, and a Conservative/Base/Optimistic scenario table. Label: "Scenarios use your assumptions, not forecasts."
7. **AI assistant**: chat grounded in data. For each question: determine city/locality (from the current search), call `/facts` (and the latest estimate), then call the built-in LLM with this system prompt: *"You are BrokerZero's data assistant. Answer ONLY from the JSON facts provided. If the facts do not contain the answer, say so. Never invent amenities, legal status, prices, or future appreciation. Do not predict future prices; offer the scenario calculator instead. Always say whether numbers are asking prices or estimates. Keep answers under 90 words."* Show **source chips** under each answer naming the data used (for example "220 Whitefield listings", "Model card", "RBI HPI"). Suggested questions: Why is the estimate a range? Which factors changed it? How does this locality compare? What rent do I need for a 3% yield?
8. **Saved & reports**: save estimates (inputs + result + timestamp) to the app database per user; list as a shortlist with Compare and Download PDF; **alerts** are opt-in toggles (estimate changes >5%, new comparable listings, monthly summary), stored as preferences; say "alerts send when new data is loaded".
9. **Negotiation practice**: setup (choose seller personality: Stubborn, Friendly, In a hurry), chat with an LLM seller. Seller rules in the system prompt: starts at the asking price; hidden minimum ≈ 97% (stubborn) / 90% (friendly) / 85% (in a hurry) of the estimated value; concedes in small steps (≈1% / 2–3% / 4% per round), never below the minimum; never reveals the minimum or the estimate; uses at least one realistic pressure line ("another buyer is visiting today"); 1–3 short sentences, polite Indian English; a deal is made when the buyer's price ≥ the seller's current price. Side panel: round, last offer, seller's price, estimated value, walk-away price (from `/predict` negotiation block), hint for the next move, Accept and Walk away. End screen: final vs asking vs estimate, ₹ saved, score /100 (lower price, holding firm under pressure, staying within budget), 3 coaching tips.
10. **Data & Limits** (linked from the footer): from `/meta`: sources, row counts, price type, no listing dates, model accuracy (typical error, R², held-out by locality), per-city error table, list of what is not included (registered transactions, dated history, legal verification), and the rule above.

## Quality and behaviour
- A **"Try a sample property"** button everywhere the form appears: Bangalore, Whitefield, 1200 sq ft, 2 BHK, asking ₹75 L, budget ₹80 L, floor 8 of 15, 3 open sides, hospital 0.8 km, park 0.5 km, planned metro 1 km.
- Show data timestamps and sources on every important dataset; show the number of records behind each locality statistic.
- Handle slow API starts (free hosting sleeps): show "Waking the service, this can take up to a minute".
- Validate inputs (size 100–20000, BHK 1–10, price > 0). Keep the last 5 searches locally.
- Keep the adjustment assumptions fixed in the API and show them as read-only labels.
- Include loading skeletons, empty states and friendly error messages. Add basic analytics events (search, estimate, save, report download) and keep the app fast.
