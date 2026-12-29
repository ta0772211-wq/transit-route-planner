"""Online journey planning through Transitous (MOTIS API). Nothing is stored on disk."""
import json
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://api.transitous.org"
VERSION = "0.1"
CONFIG = Path(__file__).resolve().parent.parent / "config.json"


class ServiceError(Exception):
    """A message that can be shown to the user as is."""


def user_agent():
    # Transitous requires every request to carry contact details.
    contact = json.loads(CONFIG.read_text(encoding="utf-8")).get("contact", "").strip()
    if not contact:
        raise ServiceError(
            "עדיין לא הוגדרו פרטי קשר (contact בקובץ config.json). "
            "שירות המסלולים דורש אותם, ולכן לא נשלחה אליו פנייה."
        )
    return f"transit-route-planner/{VERSION} ({contact})"


def _get(path, params):
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(url, headers={"User-Agent": user_agent()})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.load(response)
    except (OSError, ValueError) as error:
        raise ServiceError(f"שירות המסלולים לא ענה: {error}") from error


def places(text):
    matches = _get("/api/v1/geocode", {"text": text, "language": "he", "place": "31.8,35.0"})
    results = []
    for match in matches:
        # Israel bounding box, so that same-named places abroad are not offered.
        if not (29.4 <= match["lat"] <= 33.4 and 34.2 <= match["lon"] <= 35.9):
            continue
        areas = [a["name"] for a in match.get("areas", []) if a.get("default") or a.get("matched")]
        results.append({
            "name": match["name"],
            "area": ", ".join(dict.fromkeys(areas)),
            "type": match["type"],
            "point": match["id"] if match["type"] == "STOP" else f"{match['lat']},{match['lon']}",
        })
    return results[:8]


def plan(params):
    return _get("/api/v6/plan", params).get("itineraries", [])
