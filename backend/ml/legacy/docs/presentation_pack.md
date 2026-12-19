# BrokerZero: presentation pack

## 1. One-line pitch
BrokerZero is an AI property advisor with no commission: it estimates a fair price range from real listings, shows the evidence behind it, and lets you practise the negotiation before you meet the seller.

## 2. Three-minute demo script (use the sample property)
1. (15 s) Problem: "Most buyers cannot tell if an asking price is fair, and brokers earn only when you buy."
2. (30 s) Search "Whitefield" on Home. Point out the type-ahead showing listing counts and a data-quality hint, and the trust strip (coverage, asking prices, typical error about 21%).
3. (45 s) Click Estimate. Show the progress messages, then the summary: estimated value ₹71.6 L, range, unit rate, data quality, position bar. Say: "It is a range because our measured error is about 21%."
4. (30 s) Scroll to evidence: comparable listings with "why similar", price distribution, locality comparison. "Every number shows how many records are behind it."
5. (20 s) Why this estimate: base price, then floor, open sides, hospital and park adjustments, with the metro upside shown separately. "These adjustments are labelled as assumptions."
6. (30 s) Open the Negotiate screen. Pick Stubborn. Make an offer, get the pressure line, hold firm, finish. Show "₹ saved" and the score.
7. (10 s) Download the PDF report. Close with the data and limits page.

Backup: a recorded video of the same flow, `docs/sample_report.pdf`, and the design canvas screens.

## 3. Suggested slides (10)
1. Title and one-line pitch.
2. Problem: unclear prices, commission conflict.
3. Solution: estimate + evidence + negotiation practice.
4. Live demo (or video).
5. How it works: data → model → evidence → decision.
6. Data: two public Kaggle listing datasets, 28,216 listings used for estimates, 252 cities, asking prices, no dates. Official context: RBI House Price Index.
7. Model and honesty: gradient boosting with neighbour-price features; tested on localities the model never saw: R² about 0.75, typical error about 21%, 48% within 20%, 65% within 30%; per-city error table.
8. Trust by design: separate labels for asking prices, estimates and scenarios; ranges; data quality; no invented amenities or legal claims.
9. Features from the blueprint: search, comparables, analytics, map, calculator, assistant, saved, PDF.
10. Roadmap: geocode all listings, live OpenStreetMap amenities, registered-transaction data, dated listings for true locality history, learned adjustments, legal/RERA checks.

## 4. Numbers to quote (all from the project files)
- Training data: 28,216 listings (source B), plus 28,919 supplementary listings (source A) used only for context.
- Coverage: 252 cities, 6,394 localities.
- Held-out test (unseen localities): R² 0.75, median error about 21%, MAE about ₹27.8 L, 48% of estimates within 20% of the asking price, 65% within 30%.
- Best cities: Pune about 15%, Chennai about 17%, Bangalore about 17–18%. Weakest: Mumbai about 27%, Maharashtra-other about 34%.
- RBI HPI Q2 2026-27: 120.5, up 5.5% year on year.
Say "asking price" every time; never say "sale price".

## 5. Likely questions and honest answers
- **Where is the data from?** Two public Kaggle listing datasets (a house price prediction challenge and a metro-cities housing dataset). They contain asking prices, not registered transactions, and no dates.
- **How accurate is it?** Typical error about 21% on localities it had never seen; better in well-covered cities. That is why we show a range and a data-quality label.
- **Why not a single exact price?** It would imply precision the data cannot support.
- **How did you avoid fooling yourselves on accuracy?** We split train and test by locality, so near-duplicate listings never appear on both sides. A random split gave a higher number that we did not use.
- **Are floor, park and hospital effects learned?** No. The data lacks them, so they are small, labelled, editable assumptions.
- **Can you show price history?** Official city trend (RBI/NHB index) yes; a locality line is a labelled estimate. The listing data has no dates, so true locality history needs monthly snapshots (roadmap).
- **Is this legal advice or a valuation?** No. Title, RERA and legal status are not verified.
- **What about privacy and scraping?** The estimates use public datasets. Fresh scraping would need permission under each site's terms.
- **How does the AI assistant avoid making things up?** It receives only data returned by our API, must say when data is missing, and cites the data it used.
- **What is your edge over listing portals?** We are on the buyer's side: no commission, an evidence-based range, and negotiation practice.

## 6. Blueprint MVP checklist (from the product PDF)
- Search a locality and enter details: done in the design and API (`/search`, `/localities`).
- Model estimate with range and explanation: `/predict`.
- Comparable records and price per unit: `/comparables`.
- At least two charts on real data: distribution, locality comparison, property type (BHK).
- Interactive map with a small set of amenities: Leaflet + live OpenStreetMap (built in Emergent; verify during testing).
- Save an estimate and download a PDF report: Emergent database + `/report`.
- Data and trust checklist: sources and counts on every statistic, asking vs transactions separated, evaluation metrics on held-out data, missing data explained, no legal or guaranteed-return claims.

## 7. Before you present
- Wake the API (open `/health`) 2 minutes early.
- Test the sample property end to end, including PDF download and the map.
- Keep the video and PDF ready offline.
- Know the three numbers: 21% error, 48% within 20%, 28,216 listings.
- Do not claim registered-transaction data, true locality history, verified amenities or legal checks.
