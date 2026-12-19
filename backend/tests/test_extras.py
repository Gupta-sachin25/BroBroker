"""Tests for the consistency fix, location endpoints, accounts/saved/checklist and no-LLM fallbacks. Live API tests (see conftest)."""
import uuid

SAMPLE = {"city": "Bangalore", "locality": "Whitefield", "sqft": 1200, "bhk": 2, "asking_price": 7500000, "budget": 8000000,
          "floor": 8, "total_floors": 15, "open_sides": 3, "nearest_hospital_km": 0.8, "nearest_park_km": 0.5}


def test_predict_model_vs_adjusted_consistency(client):
    r = client.post("/predict", json=SAMPLE)
    assert r.status_code == 200
    d = r.json()
    assert d["model_estimate"] == d["breakdown"]["base_model_price"]
    assert d["adjusted_estimate"] == d["fair_price"] == d["breakdown"]["final_fair_price"]
    assert d["verdict_basis"] == "model_estimate" and d["verdict"] in ("Buy", "Negotiate", "Walk away")
    assert d["verdict_if_assumptions_hold"] in ("Buy", "Negotiate", "Walk away")
    lo, hi = d["model_range"]
    assert lo < d["model_estimate"] < hi
    ratio = SAMPLE["asking_price"] / d["model_estimate"]
    assert d["market_position"] == ("Below market" if ratio < .95 else "Fair" if ratio <= 1.05 else "Above market")
    if SAMPLE["asking_price"] > hi:
        assert d["verdict"] == "Walk away"
    assert d["negotiation"]["basis"] == "model_estimate"


def test_verdict_rules(client):
    est = client.post("/predict", json=SAMPLE).json()["model_estimate"]
    cheap = client.post("/predict", json={**SAMPLE, "asking_price": est * 0.90, "budget": est * 2}).json()
    assert cheap["verdict"] == "Buy" and cheap["market_position"] == "Below market"
    over_budget = client.post("/predict", json={**SAMPLE, "asking_price": est * 0.90, "budget": est * 0.7}).json()
    assert over_budget["verdict"] == "Walk away"        # more than 10% over budget


def test_unusual_asking_price_warning(client):
    d = client.post("/predict", json={**SAMPLE, "asking_price": 1_000_000}).json()
    assert d["unusual_asking_price"] is True and any("unusual" in w for w in d["warnings"])
    assert d["model_estimate"] > 0                       # estimate is still shown


def test_compare(client):
    other = {**SAMPLE, "locality": "Hebbal", "asking_price": 9500000}
    r = client.post("/compare", json={"properties": [SAMPLE, other]})
    assert r.status_code == 200
    d = r.json()
    assert len(d["items"]) == 2 and isinstance(d["ranges_overlap"], bool) and "how_to_read" in d
    assert client.post("/compare", json={"properties": [SAMPLE]}).status_code == 422


def test_heatmap(client):
    d = client.get("/heatmap", params={"city": "Bangalore"}).json()
    assert d["available"] and d["localities"]
    assert all(x["listings"] >= 15 and 1 <= x["band"] <= 5 for x in d["localities"])
    assert client.get("/heatmap", params={"city": "Nowhereville"}).status_code == 422


def test_amenities_never_crashes_and_never_fabricates(client):
    d = client.get("/amenities", params={"latitude": 12.97, "longitude": 77.75}).json()
    assert "available" in d
    if not d["available"]:
        assert "reason" in d and "places" not in d
    assert client.get("/amenities", params={"latitude": 90, "longitude": 77}).status_code == 422


def test_locality_score_null_when_inputs_missing(client):
    d = client.get("/locality-score", params={"city": "Bangalore", "locality": "whitefield"}).json()
    assert (d["score"] is None) == bool(d["missing_inputs"])
    assert "formula" in d
    if d["score"] is not None:
        assert 0 <= d["score"] <= 100 and len(d["inputs"]) == 6


def test_accounts_saved_alerts_checklist(client):
    email = f"t{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/auth/register", json={"email": email, "password": "password123", "name": "T"})
    assert r.status_code == 200
    assert client.post("/auth/register", json={"email": email, "password": "password123"}).status_code == 409
    assert client.post("/auth/login", json={"email": email, "password": "wrong-password"}).status_code == 401
    tok = client.post("/auth/login", json={"email": email, "password": "password123"}).json()["token"]
    H = {"Authorization": f"Bearer {tok}"}
    assert client.get("/me", headers=H).json()["email"] == email
    assert client.get("/saved").status_code == 401
    s = client.post("/saved", json={"inputs": SAMPLE, "label": "Whitefield flat"}, headers=H)
    assert s.status_code == 200
    sid = s.json()["id"]
    assert s.json()["result"]["model_estimate"] and s.json()["model_version"]
    assert [x["id"] for x in client.get("/saved", headers=H).json()] == [sid]
    assert client.put("/alerts", json={"monthly_summary": True}, headers=H).json()["alerts"]["monthly_summary"] is True
    assert client.get("/alerts", headers=H).json()["alerts"]["monthly_summary"] is True
    c = client.put(f"/checklist/{sid}", json={"items": {"rera_registration": True}}, headers=H).json()
    assert c["items"]["rera_registration"] is True and c["done"] == 1
    assert client.put(f"/checklist/{sid}", json={"items": {"bogus": True}}, headers=H).status_code == 422
    # another user cannot see it
    e2 = f"t{uuid.uuid4().hex[:8]}@example.com"
    t2 = client.post("/auth/register", json={"email": e2, "password": "password123"}).json()["token"]
    assert client.get(f"/checklist/{sid}", headers={"Authorization": f"Bearer {t2}"}).status_code == 404
    assert client.delete(f"/saved/{sid}", headers=H).status_code == 200
    assert client.get("/saved", headers=H).json() == []


def test_assistant_answers_without_crashing(client):
    r = client.post("/assistant/chat", json={"message": "Is this property overpriced?", "property": {k: v for k, v in SAMPLE.items() if k in
                    ("city", "locality", "sqft", "bhk", "asking_price", "budget")}})
    assert r.status_code == 200 and r.json()["reply"].strip()
    if r.json()["model"] == "data-only":
        assert "Model estimate" in r.json()["reply"]


def test_negotiation_never_leaks_floor(client):
    r = client.post("/negotiation/sessions", json={"personality": "stubborn", "property": {k: SAMPLE[k] for k in ("city", "locality", "sqft", "bhk", "asking_price")}})
    assert r.status_code == 200
    sid, txt = r.json()["session_id"], r.text
    for offer in (5_000_000, 6_000_000, 6_500_000):
        x = client.post(f"/negotiation/sessions/{sid}/offer", json={"offer": offer, "message": "please"})
        assert x.status_code == 200
        txt += x.text
    txt += client.get(f"/negotiation/sessions/{sid}").text
    assert "hidden" not in txt and "floor" not in txt.lower()
