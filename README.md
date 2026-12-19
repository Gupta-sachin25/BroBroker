# BroBroker — AI Property Price Estimator & Negotiation Coach

**BroBroker** is a full-stack real-estate intelligence web app built on **FastAPI + MongoDB + LightGBM** and **React 19 + Vite + TypeScript + Tailwind CSS**. It delivers ML-powered property price estimates with calibrated 80% prediction ranges, comparable asking-price listings, interactive maps, market analytics, an AI property assistant, and a persona-driven seller negotiation simulator.

> **Honest scope:** Estimates are trained on public **asking-price** listings (not registered sale prices). They are not official valuations or legal advice.

---

## Key Features

- **Fair Price Valuation (`/valuation`)**
  - LightGBM model (`v3`, Huber loss, log ₹/sq ft target, 38 leak-free features) with split-conformal 80% prediction intervals and data-quality tiers (`Good` / `Fair` / `Limited`).
  - Dynamic **Optional Property Adjustments** (floor, total floors, open sides, nearby hospital/park, planned development) labelled separately as assumptions.
  - Comparable listings, locality price distribution, asking-price position bar, and **one-click PDF report** export.
- **Negotiation Simulator (`/negotiate`)**
  - Role-play against 3 AI seller personas (**Stubborn**, **Friendly**, **In a hurry**) with a hidden floor price, round-by-round coaching, savings summary, score/grade, and full post-session replay.
- **Grounded AI Assistant (`/assistant`)**
  - Conversational Q&A grounded strictly in the property's model estimate, range, feature contributions, and locality data (supports OpenAI / Gemini via env, with a data-only fallback when no LLM key is configured).
- **Market Analytics & Advanced Intelligence (`/market`, `/advanced`)**
  - Official **RBI House Price Index** quarterly city series, locality comparisons, BHK/status breakdowns, and locality price-band heatmaps.
- **Interactive Map & Nearby Places (`/map`)**
  - City & locality search, draggable property pin that refines the estimate, OpenStreetMap nearby amenities (schools, hospitals, parks, transit, shopping), and convenience score.
- **Compare, Investment Calculator, Saved & Checklist (`/compare`, `/invest`, `/saved`, `/checklist`)**
  - Side-by-side comparison of up to 3 properties, EMI/yield/scenario calculator, JWT-authenticated shortlist & alerts, and a home-buying due-diligence checklist.

---

## Tech Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 19, TypeScript, Vite, Tailwind CSS v4, TanStack Query, React Router, Leaflet, Lucide Icons, Sonner |
| **Backend** | FastAPI, Uvicorn, Pydantic v2, Motor (async MongoDB), PyJWT, bcrypt, ReportLab |
| **ML & Data** | LightGBM, scikit-learn, pandas, NumPy, SciPy, joblib |
| **Testing** | Pytest (`pytest-asyncio`, `pytest-xdist`), Playwright, `tsc -b`, `oxlint` |

---

## Project Structure

```text
BroBroker/
├── backend/
│   ├── server.py               # FastAPI entry point (/api/*)
│   ├── routers/                # valuation, ai, extras, accounts, export
│   ├── services/               # valuation, market, assistant, negotiation, hpi, llm
│   ├── models/                 # Pydantic request/response schemas
│   ├── ml/                     # data_pipeline, features, train, metrics, hpi, monitoring
│   └── tests/                  # ML unit tests & live API tests
└── frontend/
    ├── public/                 # Favicons, webmanifest, og-image, SVG & photo assets
    └── src/
        ├── components/         # Layout, doodles, MotionPrimitives, UI primitives
        ├── pages/              # Home, Valuation, Market, Advanced, MapPage, Compare, Invest, Assistant, Negotiate, Saved, Checklist, About
        └── lib/                # Typed API client, auth store, formatters
```

---

## Running Locally

### Prerequisites
- **Python 3.11+** (tested on 3.13)
- **Node.js 20+** & **npm**
- **MongoDB** running locally on `mongodb://localhost:27017`

### 1. Backend (Port `8001`)

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # Set a random JWT_SECRET; optionally add GEMINI_API_KEY or OPENAI_API_KEY
uvicorn server:app --host 0.0.0.0 --port 8001 --reload
```

- Interactive Swagger Docs: `http://localhost:8001/api/docs`

### 2. Frontend (Port `3000`)

```bash
cd frontend
npm install
npm run dev
```

- Open **`http://localhost:3000`** (Vite proxies `/api/*` requests to `http://localhost:8001`).

---

## Verification & Tests

### Backend
```bash
cd backend
# Offline ML & negotiation unit tests
python -m pytest tests/test_ml_unit.py -q

# Live API tests (requires uvicorn running on :8001)
python -m pytest tests/test_api.py tests/test_extras.py tests/test_tscheck_health_and_predict.py -q
```

### Frontend
```bash
cd frontend
npm run typecheck    # tsc -b --noEmit
npm run lint         # oxlint
npm run build        # tsc -b && vite build
```

---

## Retraining the Price Model

```bash
cd backend
python -m ml.data_pipeline      # Clean & version dataset
python -m ml.train --quick      # Train & evaluate (use without --quick for full CV search)
python -m ml.report             # Regenerate ml/reports/MODEL_REPORT.md
```

---

## License & Credits

- Photo assets in `frontend/public/images/` are freely licensed under the Pexels License (see `frontend/public/images/CREDITS.md`).
- City House Price Index data is compiled from Reserve Bank of India (RBI DBIE).
