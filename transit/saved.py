"""Regular trips. Kept only on this computer (data.json is never uploaded)."""
import json
import os
import re
import threading
import uuid
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "data.json"
LOCK = threading.Lock()


def load():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []


def _write(trips):
    # Written aside and swapped in, so a crash cannot leave half a file.
    temp = FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(trips, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, FILE)


def clean(trip):
    """Checks what arrived from the page. Raises ValueError."""
    name = str(trip.get("name", "")).strip()[:60]
    days = sorted({int(d) for d in trip.get("days", [])})
    arrive = str(trip.get("arrive", ""))
    lead = int(trip.get("lead", 20))
    if not name or not days or not set(days) <= set(range(7)):
        raise ValueError("name or days")
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", arrive) or not 1 <= lead <= 120:
        raise ValueError("time")
    if not trip.get("from") or not trip.get("to"):
        raise ValueError("places")
    return {"name": name, "days": days, "arrive": arrive, "lead": lead,
            "from": str(trip["from"]), "to": str(trip["to"])}


def add(trip):
    with LOCK:
        _write(load() + [{"id": uuid.uuid4().hex, **clean(trip)}])


def remove(trip_id):
    with LOCK:
        _write([t for t in load() if t["id"] != trip_id])
