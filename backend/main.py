from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from alerts import CATEGORIES, fetch_history, fetch_live_alerts, load_cities

app = FastAPI(title="Israel Missile Alert Map")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

FRONTEND_DIR = Path(__file__).parent.parent / "frontend"
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
def root():
    return FileResponse(str(FRONTEND_DIR / "index.html"))


@app.get("/api/alerts")
def get_alerts(
    hours: float = Query(default=24.0, ge=0.0, description="Hours of history to fetch"),
    minutes: float = Query(default=0.0, ge=0.0, description="Additional minutes (added to hours)"),
    categories: str = Query(default="1", description="Comma-separated category IDs to include, e.g. '1,13,14'"),
    latest_only: bool = Query(default=False, description="Return only the most recent alert per city"),
):
    """Return alerts from the past X hours + Y minutes, filtered by category."""
    total_hours = hours + minutes / 60.0
    if total_hours <= 0:
        total_hours = 24.0
    try:
        cat_set = {int(c) for c in categories.split(",") if c.strip()}
    except ValueError:
        cat_set = {1}
    history = fetch_history(total_hours, categories=cat_set, latest_only=latest_only)
    return JSONResponse({"alerts": history, "total_hours": total_hours})


@app.get("/api/categories")
def get_categories():
    """Return the list of known alert categories."""
    return JSONResponse({"categories": [
        {"id": k, "key": v["key"], "label_he": v["label_he"], "label_en": v["label_en"]}
        for k, v in CATEGORIES.items()
    ]})


@app.get("/api/live")
def get_live():
    """Return currently active alerts (real-time)."""
    live = fetch_live_alerts()
    return JSONResponse({"alerts": live})


@app.get("/api/cities")
def get_cities():
    """Return all known cities with coordinates, sorted by English name."""
    db = load_cities()
    cities = sorted(
        [{"name_he": k, "name_en": v.get("name_en", k), "lat": v["lat"], "lon": v["lon"]}
         for k, v in db.items()],
        key=lambda c: c["name_en"],
    )
    return JSONResponse({"cities": cities})


@app.get("/api/health")
def health():
    return {"status": "ok"}
