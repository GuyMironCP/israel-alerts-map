import json
from datetime import datetime, timedelta
from pathlib import Path

import requests

CITIES_PATH = Path(__file__).parent.parent / "data" / "cities.json"

HISTORY_URL = "https://alerts-history.oref.org.il/Shared/Ajax/GetAlarmsHistory.aspx?lang=he&mode=1"
LIVE_URL = "https://www.oref.org.il/WarningMessages/alert/alerts.json"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Referer": "https://www.oref.org.il/",
    "X-Requested-With": "XMLHttpRequest",
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "Accept-Language": "he-IL,he;q=0.9,en-US;q=0.8,en;q=0.7",
}

# Known alert categories
CATEGORIES = {
    1:  {"key": "rockets",  "label_he": "ירי רקטות וטילים",                          "label_en": "Missiles & Rockets"},
    13: {"key": "allclear", "label_he": "ניתן לצאת מהמרחב המוגן",                    "label_en": "All Clear"},
    14: {"key": "warning",  "label_he": "בדקות הקרובות צפויות להתקבל התרעות",        "label_en": "Incoming Warning"},
}

_cities_db: dict | None = None


def load_cities() -> dict:
    global _cities_db
    if _cities_db is None:
        with open(CITIES_PATH, encoding="utf-8") as f:
            _cities_db = json.load(f)
    return _cities_db


def get_coords(city_name: str) -> dict | None:
    """Look up coordinates for a Hebrew city/area name.
    Falls back to fuzzy prefix matching if exact match not found."""
    db = load_cities()
    if city_name in db:
        return db[city_name]

    # Try stripping sub-area suffix (e.g. "תל אביב - מרכז" -> "תל אביב")
    if " - " in city_name:
        base = city_name.split(" - ")[0].strip()
        if base in db:
            entry = db[base].copy()
            entry["approximate"] = True
            return entry

    # Prefix / substring match
    for key, val in db.items():
        if city_name.startswith(key) or key.startswith(city_name):
            entry = val.copy()
            entry["approximate"] = True
            return entry

    return None


def fetch_live_alerts() -> list[dict]:
    """Fetch currently active alerts from the live endpoint."""
    try:
        resp = requests.get(LIVE_URL, headers=HEADERS, timeout=5)
        resp.raise_for_status()
        text = resp.content.decode("utf-8-sig").strip()
        if not text:
            return []
        data = json.loads(text)
        if not data or "data" not in data:
            return []

        cat_id = int(data.get("cat", 1))
        cat_info = CATEGORIES.get(cat_id, {"key": "other", "label_he": data.get("title", ""), "label_en": "Alert"})

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        results = []
        for city_name in data["data"]:
            coords = get_coords(city_name)
            if not coords:
                continue
            results.append({
                "city": city_name,
                "city_en": coords.get("name_en", city_name),
                "lat": coords["lat"],
                "lon": coords["lon"],
                "time": now_str,
                "is_live": True,
                "approximate": coords.get("approximate", False),
                "category": cat_id,
                "category_key": cat_info["key"],
                "alert_type": cat_info["label_he"],
            })
        return results
    except Exception:
        return []


def fetch_history(
    hours: float = 24.0,
    categories: set[int] | None = None,
    latest_only: bool = False,
) -> list[dict]:
    """Fetch alert history for the past `hours` hours.
    `categories` is a set of category IDs to include; defaults to {1} (rockets only).
    When `latest_only` is True, only the most recent alert per city is returned.
    """
    since = datetime.now() - timedelta(hours=hours)
    # In latest_only mode fetch all categories so the current state is accurate,
    # then re-apply the user's category filter after deduplication.
    fetch_cats = set(CATEGORIES.keys()) if latest_only else (categories if categories is not None else {1})
    display_cats = categories if categories is not None else {1}

    try:
        resp = requests.get(HISTORY_URL, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        text = resp.content.decode("utf-8-sig").strip()
        if not text:
            return []
        raw = json.loads(text)
        if not isinstance(raw, list):
            return []

        results = []
        for item in raw:
            cat_id = item.get("category")
            if cat_id not in fetch_cats:
                continue

            alert_date_str = item.get("alertDate", "")
            try:
                # New API uses ISO format: "2026-03-02T08:06:00"
                alert_dt = datetime.strptime(alert_date_str, "%Y-%m-%dT%H:%M:%S")
            except ValueError:
                try:
                    alert_dt = datetime.strptime(alert_date_str, "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    continue

            if alert_dt < since:
                continue

            city_name = item.get("data", "").strip()
            if not city_name:
                continue

            coords = get_coords(city_name)
            if not coords:
                continue

            # Reconstruct full timestamp: date from alertDate + time from time field
            time_of_day = item.get("time", alert_date_str[11:])
            time_str = f"{alert_date_str[:10]} {time_of_day}"

            cat_info = CATEGORIES.get(cat_id, {"key": "other", "label_he": item.get("category_desc", ""), "label_en": "Alert"})
            results.append({
                "city": city_name,
                "city_en": coords.get("name_en", city_name),
                "lat": coords["lat"],
                "lon": coords["lon"],
                "time": time_str,
                "is_live": False,
                "approximate": coords.get("approximate", False),
                "category": cat_id,
                "category_key": cat_info["key"],
                "alert_type": cat_info["label_he"],
            })

        if latest_only:
            # Keep only the most recent alert per city, then apply category filter
            city_latest: dict[str, dict] = {}
            for item in results:
                city = item["city"]
                if city not in city_latest or item["time"] > city_latest[city]["time"]:
                    city_latest[city] = item
            results = [a for a in city_latest.values() if a["category"] in display_cats]

        return results

    except Exception:
        return []
