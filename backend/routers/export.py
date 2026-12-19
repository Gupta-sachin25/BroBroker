"""Private project download. The token lives in /app/exports/.token (not in code).

GET/HEAD /api/export/{token}             -> small HTML page with a download button (works in in-app / mobile browsers)
GET/HEAD /api/export/{token}/{filename}  -> the zip itself (HEAD supported: phone download managers probe with HEAD first)
"""
import html
import secrets
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, HTMLResponse

router = APIRouter(tags=["export"])
EXPORT_DIR = Path(__file__).resolve().parents[2] / "exports"


def _check(token: str) -> None:
    tok_file = EXPORT_DIR / ".token"
    if not tok_file.exists() or not secrets.compare_digest(token, tok_file.read_text().strip()):
        raise HTTPException(404, "not found")


@router.api_route("/export/{token}", methods=["GET", "HEAD"], include_in_schema=False)
async def export_page(token: str):
    _check(token)
    files = sorted(EXPORT_DIR.glob("*.zip"))
    items = "".join(
        f'<a class="btn" href="/api/export/{html.escape(token)}/{html.escape(f.name)}" target="_blank" rel="noopener" download>Download {html.escape(f.name)}<small>{f.stat().st_size / 1e6:.1f} MB</small></a>'
        for f in files) or "<p>No package available.</p>"
    return HTMLResponse(f"""<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
<title>BrokerZero download</title><style>body{{font-family:system-ui,sans-serif;margin:0;padding:32px 20px;background:#f4f6fa;color:#0b1b3a}}
h1{{font-size:22px}}p{{color:#4b5565;line-height:1.5}}.btn{{display:block;background:#0b1b3a;color:#fff;text-decoration:none;padding:18px;border-radius:12px;
font-size:17px;margin:18px 0;text-align:center}}.btn small{{display:block;opacity:.75;font-size:13px;margin-top:4px}}</style></head>
<body><h1>BrokerZero project files</h1>{items}
<p>If nothing happens, open this page in Chrome or Safari (not inside another app), or long-press the button and choose "Download link".</p></body></html>""")


@router.api_route("/export/{token}/{filename}", methods=["GET", "HEAD"], include_in_schema=False)
async def download_export(token: str, filename: str):
    _check(token)
    path = EXPORT_DIR / Path(filename).name
    if path.suffix != ".zip" or not path.exists():
        raise HTTPException(404, "not found")
    return FileResponse(path, media_type="application/zip", filename=path.name)
