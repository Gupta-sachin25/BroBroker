"""Criterion: GET /api/export/{token} returns 200 HTML with a visible download button."""
import httpx

from .conftest import BACKEND_URL


def test_export_page_valid_token_shows_download_button(export_token, export_zip_name):
    resp = httpx.get(f"{BACKEND_URL}/api/export/{export_token}", timeout=30.0)
    assert resp.status_code == 200, f"expected 200, got {resp.status_code}: {resp.text[:300]}"
    assert "text/html" in resp.headers.get("content-type", "")
    body = resp.text
    assert f"Download {export_zip_name}" in body, body[:500]
    assert "15.5 MB" in body, body[:500]
