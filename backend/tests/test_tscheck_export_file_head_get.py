"""Criterion: direct file link works with GET and HEAD (phone download managers probe with HEAD)."""
import httpx

from .conftest import BACKEND_URL


def test_export_file_head_and_get(export_token, export_zip_name):
    url = f"{BACKEND_URL}/api/export/{export_token}/{export_zip_name}"

    head_resp = httpx.head(url, timeout=30.0)
    assert head_resp.status_code == 200, f"HEAD expected 200, got {head_resp.status_code}"
    assert head_resp.headers.get("content-type") == "application/zip"
    assert "attachment" in head_resp.headers.get("content-disposition", "")

    get_resp = httpx.get(url, timeout=60.0)
    assert get_resp.status_code == 200, f"GET expected 200, got {get_resp.status_code}"
    assert get_resp.headers.get("content-type") == "application/zip"
    assert "attachment" in get_resp.headers.get("content-disposition", "")
    assert len(get_resp.content) == 15470352
    assert get_resp.content[:2] == b"PK"
