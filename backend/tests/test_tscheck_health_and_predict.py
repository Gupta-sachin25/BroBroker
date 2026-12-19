"""Criterion: existing API still healthy after the export route change."""
import httpx

from .conftest import BACKEND_URL


def test_health_ok_and_model_v3(client):
    resp = client.get("/health")
    assert resp.status_code == 200, f"expected 200, got {resp.status_code}: {resp.text[:300]}"
    data = resp.json()
    assert data.get("ok") is True, data
    assert str(data.get("model_version", "")).startswith("v3"), data


def test_predict_returns_fair_price(client):
    payload = {
        "city": "Bangalore",
        "locality": "whitefield",
        "sqft": 1200,
        "bhk": 2,
        "asking_price": 8500000,
    }
    resp = client.post("/predict", json=payload)
    assert resp.status_code == 200, f"expected 200, got {resp.status_code}: {resp.text[:300]}"
    data = resp.json()
    assert "fair_price" in data, data
    assert isinstance(data["fair_price"], (int, float))
