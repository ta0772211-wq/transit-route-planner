"""Checks against Open Bus Stride whether a planned trip really ran lately."""
import json
import re
import urllib.parse
import urllib.request
from datetime import date, timedelta

BASE = "https://open-bus-stride-api.hasadna.org.il"


def trip_prefix(trip_id):
    """'..._il-Israel-MOT_584874489_281226' -> '584874489_' (the Ministry trip number)."""
    found = re.search(r"Israel-MOT_(\d+)_\d{6}$", trip_id or "")
    return f"{found.group(1)}_" if found else None


def _get(path, params):
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(url, headers={"User-Agent": "transit-route-planner/0.1"})
    with urllib.request.urlopen(request, timeout=45) as response:
        return json.load(response)


def summarize(planned_rows, real_rows):
    """Counts days, not rows: one trip can be reported by more than one vehicle."""
    planned = {row["gtfs_route__date"] for row in planned_rows}
    ran = {
        row["gtfs_route__date"] for row in real_rows
        if row.get("first_vehicle_location_id")
    } & planned
    return {"ran": len(ran), "planned": len(planned)}


def history(trip_id, today=None):
    """Returns {'ran', 'planned'} for the last two weeks, or None if it cannot be checked."""
    prefix = trip_prefix(trip_id)
    if not prefix:
        return None
    today = today or date.today()
    # The last day or so is not processed yet, so it is left out.
    first, last = today - timedelta(days=15), today - timedelta(days=2)
    period = {"gtfs_route__date_from": str(first), "gtfs_route__date_to": str(last), "limit": 100}
    try:
        planned = _get("/gtfs_rides/list", {"journey_ref_prefix": prefix, **period})
        # Only buses report their location here. A train would look as if it never ran.
        if not planned or any(r.get("gtfs_route__route_type") != "3" for r in planned):
            return None
        # Narrowing by line and time makes this query many times faster.
        real = _get("/siri_rides/list", {
            "gtfs_ride__journey_ref_prefix": prefix,
            "siri_route__line_refs": ",".join(sorted({str(r["gtfs_route__line_ref"]) for r in planned})),
            "siri_route__operator_refs": ",".join(sorted({str(r["gtfs_route__operator_ref"]) for r in planned})),
            "scheduled_start_time_from": f"{first}T00:00:00+00:00",
            "scheduled_start_time_to": f"{last + timedelta(days=1)}T00:00:00+00:00",
            **period,
        })
    except (OSError, ValueError, KeyError):
        return None
    return summarize(planned, real)
