"""Criterion: link stays private. Wrong token / path traversal / non-zip filename -> 404."""
import httpx

from .conftest import BACKEND_URL


def test_export_wrong_token_page_404(export_zip_name):
    resp = httpx.get(f"{BACKEND_URL}/api/export/wrongtoken", timeout=30.0)
    assert resp.status_code == 404, f"expected 404, got {resp.status_code}"

    resp2 = httpx.get(f"{BACKEND_URL}/api/export/wrongtoken/{export_zip_name}", timeout=30.0)
    assert resp2.status_code == 404, f"expected 404, got {resp2.status_code}"


def test_export_path_traversal_and_non_zip_404(export_token):
    traversal_url = f"{BACKEND_URL}/api/export/{export_token}/..%2F.token"
    resp = httpx.get(traversal_url, timeout=30.0)
    assert resp.status_code == 404, f"traversal expected 404, got {resp.status_code}: {resp.text[:200]}"

    non_zip_url = f"{BACKEND_URL}/api/export/{export_token}/notazip.txt"
    resp2 = httpx.get(non_zip_url, timeout=30.0)
    assert resp2.status_code == 404, f"non-zip expected 404, got {resp2.status_code}"
