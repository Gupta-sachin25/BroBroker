"""Live API tests against the running backend (uvicorn on :8001)."""
import json

import httpx
import pytest

SAMPLE = {"city": "Bangalore", "locality": "whitefield", "sqft": 1200, "bhk": 2, "asking_price": 8_500_000, "budget": 9_000_000}


def walk(obj):
    """Yield every key and value in a nested JSON structure."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from walk(v)
    else:
        yield obj


def test_health_and_model_loaded(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["ok"] and r.json()["model_version"].startswith("v3")


def test_cities_localities(client):
    cities = client.get("/cities").json()
    assert cities[0]["listings"] > 1000
    locs = client.get("/localities", params={"city": "Pune"}).json()
    assert len(locs) > 10
    assert client.get("/localities", params={"city": "Atlantis"}).status_code == 422


@pytest.mark.parametrize("case", [
    {"city": "Bangalore", "locality": "whitefield", "sqft": 1200, "bhk": 2},
    {"city": "Mumbai", "locality": "andheri west", "sqft": 650, "bhk": 1},
    {"city": "Pune", "locality": "wakad", "sqft": 1600, "bhk": 3},
    {"city": "Noida", "locality": "sector 137", "sqft": 2400, "bhk": 4},
    {"city": "Kolkata", "locality": "new town", "sqft": 1000, "bhk": 2, "under_construction": 1, "resale": 0},
    {"city": "Chennai", "locality": "some brand new layout", "sqft": 1100, "bhk": 2},   # unseen locality
])
def test_predict_various(client, case):
    body = {"asking_price": 9_000_000, **case}
    r = client.post("/predict", json=body)
    assert r.status_code == 200, r.text
    j = r.json()
    lo, hi = j["fair_range"]
    assert lo < j["fair_price"] < hi
    assert j["price_per_sqft"] == round(j["fair_price"] / case["sqft"])
    assert j["reliability"]["label"] in {"High", "Medium", "Low"} and j["reliability"]["typical_error_pct"] > 0
    assert j["comparable_basis"] in {"strong", "limited"} and j["limitations"]
    assert j["verdict"] in {"Buy", "Negotiate", "Walk away"}
    for k in ["negotiation", "breakdown", "confidence", "data_quality", "market_position"]:   # legacy fields kept
        assert k in j


def test_predict_unseen_locality_is_limited(client):
    j = client.post("/predict", json={**SAMPLE, "locality": "zzqx imaginary enclave"}).json()
    assert j["comparable_basis"] == "limited" and j["listings_in_locality" if "listings_in_locality" in j else "comparable_records_in_locality"] == 0


@pytest.mark.parametrize("bad,code", [
    ({**SAMPLE, "sqft": 50}, 422), ({**SAMPLE, "bhk": 0}, 422), ({**SAMPLE, "city": "Atlantis"}, 422),
    ({k: v for k, v in SAMPLE.items() if k != "locality"}, 422), ({**SAMPLE, "asking_price": -5}, 422), ({**SAMPLE, "posted_by": "Robot"}, 422),
])
def test_predict_invalid_inputs(client, bad, code):
    assert client.post("/predict", json=bad).status_code == code


def test_market_endpoints(client):
    c = client.get("/comparables", params={"city": "Bangalore", "locality": "whitefield", "sqft": 1200, "bhk": 2}).json()
    assert c["comparables"] and c["comparables"][0]["type"] == "Listing (asking price)"
    d = client.get("/distribution", params={"city": "Pune", "locality": "wakad"}).json()
    assert d["records"] > 0 and d["p25"] <= d["median"] <= d["p75"]
    assert client.get("/property-types", params={"city": "Pune"}).json()["groups"]
    assert client.get("/facts", params={"city": "Pune"}).json()["model"]["version"].startswith("v3")
    assert client.get("/search", params={"q": "whitef"}).json()[0]["city"] == "Bangalore"
    assert client.post("/invest", json={"price": 8_000_000, "monthly_rent": 25_000}).json()["emi_per_month"] > 0
    r = client.post("/report", json=SAMPLE)
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf" and r.content[:4] == b"%PDF"


def test_model_endpoints(client):
    cur = client.get("/models/current").json()
    assert cur["kind"] == "v3" and cur["card"]["promoted_over_legacy"]
    ev = client.get("/models/evaluation").json()
    assert "legacy_v2_retrained_same_split" in ev["test"] and ev["segments_v3"]["city"]
    assert client.get("/models/data-quality").json()["report"]["steps"]
    assert client.get("/models/drift").json()["status"] in {"ok", "insufficient_data"}


# ---------------------------------------------------------------- negotiation (LLM words, deterministic numbers)
def test_negotiation_multi_turn_hidden_floor(client):
    with httpx.Client(base_url=str(client.base_url), timeout=120) as c:
        r = c.post("/negotiation/sessions", json={"personality": "hurry", "property": SAMPLE})
        assert r.status_code == 200, r.text
        s = r.json()
        sid, ask = s["session_id"], s["asking_price"]
        responses = [s]
        for offer in [7_000_000, 7_400_000, 7_700_000, 7_900_000]:
            s = c.post(f"/negotiation/sessions/{sid}/offer", json={"offer": offer, "message": "I have seen similar flats for less."}).json()
            responses.append(s)
            assert s["current_seller_price"] <= ask
            if s["status"] != "open":
                break
        if s["status"] in ("open", "final_offer"):
            s = c.post(f"/negotiation/sessions/{sid}/accept").json()
            responses.append(s)
        assert s["status"] == "deal" and s["final_price"] <= ask
        assert s["savings_vs_asking"] == ask - s["final_price"] and s["result"]["score"] >= 0
        assert len(s["history"]) >= 3 and all(h["seller_message"] for h in s["history"])
        responses.append(c.get(f"/negotiation/sessions/{sid}").json())
        responses.append(c.get("/negotiation/sessions").json())
        for resp in responses:
            keys = {str(x).lower() for x in walk(resp) if isinstance(x, str)}
            assert not any(k in keys for k in ["hidden", "floor", "min_price", "minimum_price"]), "hidden seller data leaked"
        assert c.post(f"/negotiation/sessions/{sid}/offer", json={"offer": 8_000_000}).status_code == 409


def test_negotiation_validation(client):
    assert client.post("/negotiation/sessions", json={"personality": "angry", "property": SAMPLE}).status_code == 422
    assert client.post("/negotiation/sessions", json={"personality": "friendly", "property": {"city": "Pune"}}).status_code == 422
    assert client.get("/negotiation/sessions/does-not-exist").status_code == 404


# ---------------------------------------------------------------- assistant (grounded on backend data)
def test_assistant_grounded_multi_turn(client):
    with httpx.Client(base_url=str(client.base_url), timeout=180) as c:
        r = c.post("/assistant/chat", json={"message": "Is this property overpriced? What is the fair price?", "property": SAMPLE})
        assert r.status_code == 200, r.text
        j = r.json()
        v = j["grounding"]["valuation"]
        assert v["fair_price"] > 0 and j["reply"]
        sid = j["session_id"]
        r2 = c.post("/assistant/chat", json={"session_id": sid, "message": "How much should I negotiate, and how reliable is this?"})
        assert r2.status_code == 200
        j2 = r2.json()
        assert j2["grounding"]["valuation"]["negotiation"]["opening_offer"] == v["negotiation"]["opening_offer"]   # same model numbers
        hist = c.get(f"/assistant/sessions/{sid}").json()
        assert len(hist["messages"]) == 4
        r3 = c.post("/assistant/chat", json={"message": "What should I check before buying?"})
        assert r3.status_code == 200 and "note" in r3.json()["grounding"]
    assert client.post("/assistant/chat", json={"session_id": "nope", "message": "hi"}).status_code == 404
    assert client.post("/assistant/chat", json={"message": ""}).status_code == 422


# ---------------------------------------------------------------- RBI city price history + replay
def test_price_history_official_index(client):
    r = client.get("/price-history", params={"city": "Mumbai"})
    assert r.status_code == 200
    j = r.json()
    assert j["base"] == "2022-23 = 100" and len(j["city_index"]) >= 16 and j["city_index"][0]["quarter"] == "Q1:2022-23"
    assert "estimated_ppsf" not in j                      # no invented locality rupee history
    assert client.get("/price-history", params={"city": "Noida"}).json()["hpi_city"] == "Gautam Buddha Nagar"
    assert client.get("/price-history", params={"city": "Gurgaon"}).status_code == 404
    assert client.get("/price-history", params={"city": "Atlantis"}).status_code == 422


def test_predict_includes_city_index(client):
    j = client.post("/predict", json=SAMPLE).json()
    ci = j["city_price_index"]
    assert ci["available"] and ci["hpi_city"] == "Bangalore" and ci["recent"] and "NOT applied" in ci["note"]
    assert j["fair_price"] == j["breakdown"]["final_fair_price"]        # index does not alter the estimate
    j2 = client.post("/predict", json={**SAMPLE, "city": "Gurgaon", "locality": "sector 57"}).json()
    assert j2["city_price_index"]["available"] is False


def test_negotiation_replay(client):
    with httpx.Client(base_url=str(client.base_url), timeout=120) as c:
        s = c.post("/negotiation/sessions", json={"personality": "friendly", "property": SAMPLE}).json()
        sid = s["session_id"]
        assert c.get(f"/negotiation/sessions/{sid}/replay").status_code == 409          # not finished
        s = c.post(f"/negotiation/sessions/{sid}/offer", json={"offer": 6_800_000, "message": "Comparable flats list near 66 lakh."}).json()
        if s["status"] in ("open", "final_offer"):
            s = c.post(f"/negotiation/sessions/{sid}/accept").json()
        rep = c.get(f"/negotiation/sessions/{sid}/replay")
        assert rep.status_code == 200
        j = rep.json()
        assert len(j["rounds"]) == len(s["history"]) and j["rounds"][1]["buyer_offer"] == 6_800_000
        assert j["rounds"][1]["coaching"] and j["lessons"] and j["summary"]["final_price"] == s["final_price"]
        keys = {str(x).lower() for x in walk(j) if isinstance(x, str)}
        assert not any(k in keys for k in ["hidden", "floor"])
    assert client.get("/negotiation/sessions/nope/replay").status_code == 404
