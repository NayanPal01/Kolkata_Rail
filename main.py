"""
KolkataRail — ROOT main.py
Single entry point that:
  1. Serves all HTML files from D:\2026\KR@\
  2. Proxies /api/* and /sim/* to crowdIntelligence (port 8000)
  3. Proxies /fir/* and /ai/* to NirbhayaSathi (port 8001)

Run with:
    uvicorn main:app --host 0.0.0.0 --port 5000 --reload

Then open on phone: http://10.33.248.235:5000/portal.html
"""

import pathlib
import httpx
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse, Response, HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

ROOT = pathlib.Path(__file__).resolve().parent   # D:\2026\KR@

app = FastAPI(title="KolkataRail Portal", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── HTML file routes ───────────────────────────────────────────────
HTML_FILES = [
    "portal.html",
    "index.html",
    "simulation.html",
    "nischaysathi.html",
    "policedashboard.html",
]

for _html in HTML_FILES:
    _path = str(ROOT / _html)
    # closure to capture path correctly
    def _make_route(p):
        async def _serve():
            if not pathlib.Path(p).exists():
                return HTMLResponse(f"<h2>File not found: {p}</h2>", status_code=404)
            return FileResponse(p, media_type="text/html")
        return _serve

    app.add_api_route(f"/{_html}", _make_route(_path), methods=["GET"])

@app.get("/")
async def root():
    return FileResponse(str(ROOT / "portal.html"), media_type="text/html")


# ── Proxy helpers ──────────────────────────────────────────────────
CROWD_BASE = "http://127.0.0.1:8000"   # crowdIntelligence
SATHI_BASE = "http://127.0.0.1:8001"   # NirbhayaSathi

async def _proxy(request: Request, base_url: str, path: str) -> Response:
    url = f"{base_url}/{path}"
    body = await request.body()
    headers = dict(request.headers)
    headers.pop("host", None)

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.request(
                method=request.method,
                url=url,
                params=dict(request.query_params),
                content=body,
                headers=headers,
            )
        return Response(
            content=resp.content,
            status_code=resp.status_code,
            headers=dict(resp.headers),
        )
    except httpx.ConnectError:
        raise HTTPException(
            status_code=503,
            detail=f"Backend at {base_url} is not running. Start it first."
        )


# ── Proxy: crowdIntelligence routes ───────────────────────────────
# /api/*, /sim/*, /health, /languages
@app.api_route("/api/{path:path}", methods=["GET","POST","PUT","DELETE","PATCH"])
async def proxy_crowd_api(request: Request, path: str):
    return await _proxy(request, CROWD_BASE, f"api/{path}")

@app.api_route("/sim/{path:path}", methods=["GET","POST","PUT","DELETE","PATCH"])
async def proxy_sim(request: Request, path: str):
    return await _proxy(request, CROWD_BASE, f"sim/{path}")


# ── Proxy: NirbhayaSathi routes ────────────────────────────────────
# /fir/*, /ai/*, /resources, /police-station, /languages
@app.api_route("/fir/{path:path}", methods=["GET","POST","PUT","DELETE","PATCH"])
async def proxy_fir(request: Request, path: str):
    return await _proxy(request, SATHI_BASE, f"fir/{path}")

@app.api_route("/ai/{path:path}", methods=["GET","POST","PUT","DELETE","PATCH"])
async def proxy_ai(request: Request, path: str):
    return await _proxy(request, SATHI_BASE, f"ai/{path}")

@app.api_route("/resources", methods=["GET","POST"])
async def proxy_resources(request: Request):
    return await _proxy(request, SATHI_BASE, "resources")

@app.api_route("/police-station", methods=["GET"])
async def proxy_police_station(request: Request):
    return await _proxy(request, SATHI_BASE, "police-station")

@app.api_route("/languages", methods=["GET"])
async def proxy_languages(request: Request):
    return await _proxy(request, SATHI_BASE, "languages")


# ── Static assets (images, css, js) — MUST BE LAST ────────────────
app.mount("/", StaticFiles(directory=str(ROOT), html=False), name="static")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=5000, reload=True)