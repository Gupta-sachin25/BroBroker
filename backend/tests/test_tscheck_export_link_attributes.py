"""Criterion: download button must not get trapped in an embedding iframe (e.g. Emergent chat
preview panel). The anchor must carry target=_blank, rel=noopener, a download attribute, and an
absolute href pointing at /api/export/{token}/{filename} so it escapes any parent frame."""
import re

import httpx

from .conftest import BACKEND_URL


def test_export_page_download_link_has_escape_frame_attributes(export_token, export_zip_name):
    resp = httpx.get(f"{BACKEND_URL}/api/export/{export_token}", timeout=30.0)
    assert resp.status_code == 200, f"expected 200, got {resp.status_code}: {resp.text[:300]}"
    body = resp.text

    # Find the anchor tag for the download button.
    match = re.search(r'<a\s+[^>]*>Download ' + re.escape(export_zip_name), body)
    assert match, f"download anchor not found in body: {body[:800]}"
    anchor_tag = match.group(0)

    assert 'target="_blank"' in anchor_tag, anchor_tag
    assert 'rel="noopener"' in anchor_tag, anchor_tag
    assert re.search(r'\bdownload\b', anchor_tag), anchor_tag

    href_match = re.search(r'href="([^"]+)"', anchor_tag)
    assert href_match, anchor_tag
    href = href_match.group(1)
    assert href == f"/api/export/{export_token}/{export_zip_name}", href
    assert href.startswith("/"), "href must be absolute-path so it is not resolved relative to an embedding frame"
