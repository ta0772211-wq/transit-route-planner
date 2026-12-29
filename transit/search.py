"""Builds the query, enforces the user's limits and labels every ride."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from . import openbus, transitous

MAX_TRANSFERS = 2
MAX_WALK_SECONDS = 15 * 60  # walking in the whole route, together
LONGER_WALK_SECONDS = 30 * 60  # offered separately, and said so
BUFFER_MINUTES = 5
SAFE_BUFFER_MINUTES = 10  # last bus of the day, or Friday

FRIDAY = 4


def local(text):
    """Any ISO time -> this computer's local time."""
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone()


def build_query(origin, destination, mode, day, clock):
    """mode: 'depart' (leave at), 'arrive' (arrive by), 'last' (latest way of that day)."""
    if mode == "last":
        # A service day runs past midnight.
        moment = datetime.fromisoformat(f"{day}T03:00") + timedelta(days=1)
    else:
        moment = datetime.fromisoformat(f"{day}T{clock}")
    friday = datetime.fromisoformat(day).weekday() == FRIDAY
    buffer = SAFE_BUFFER_MINUTES if friday or mode == "last" else BUFFER_MINUTES
    return {
        "fromPlace": origin,
        "toPlace": destination,
        "time": moment.astimezone().isoformat(),
        "arriveBy": "false" if mode == "depart" else "true",
        "maxTransfers": MAX_TRANSFERS,
        "maxPreTransitTime": MAX_WALK_SECONDS,
        "maxPostTransitTime": MAX_WALK_SECONDS,
        "maxDirectTime": MAX_WALK_SECONDS,
        "minTransferTime": buffer,
        "searchWindow": {"depart": 3 * 3600, "arrive": 3 * 3600, "last": 8 * 3600}[mode],
        "numItineraries": 8,
    }, buffer


def is_walk(leg):
    return leg["mode"] == "WALK"


def fits_limits(itinerary, buffer, max_walk=MAX_WALK_SECONDS):
    legs = itinerary["legs"]
    rides = [leg for leg in legs if not is_walk(leg)]
    if not rides or any(leg.get("cancelled") for leg in rides):
        return False
    walks = [leg["duration"] for leg in legs if is_walk(leg)]
    # No single walk is ever longer than the limit.
    if sum(walks) > max_walk or any(w > MAX_WALK_SECONDS for w in walks):
        return False
    changes = 0
    previous, walking = None, 0
    for leg in legs:
        if is_walk(leg):
            walking += leg["duration"]
            continue
        if previous and not leg.get("interlineWithPreviousLeg"):
            changes += 1
            spare = (local(leg["startTime"]) - local(previous["endTime"])).total_seconds()
            if spare - walking < buffer * 60:
                return False
        previous, walking = leg, 0
    return changes <= MAX_TRANSFERS


def label(leg, history):
    if leg.get("realTime"):
        return "live", "חי: יש נתון זמן אמת"
    if history and history["planned"] and history["ran"] * 2 >= history["planned"]:
        return "proven", f"מוכח: יצא ב-{history['ran']} מתוך {history['planned']} ימים"
    if history and history["planned"]:
        return "doubt", f"זהירות: תועד רק ב-{history['ran']} מתוך {history['planned']} ימים"
    return "planned", "מתוכנן: בלוח הזמנים בלבד, לא אומת"


def present(itinerary, histories):
    legs = []
    for leg in itinerary["legs"]:
        item = {
            "walk": is_walk(leg),
            "from": leg["from"]["name"],
            "to": leg["to"]["name"],
            "start": local(leg["startTime"]).strftime("%H:%M"),
            "end": local(leg["endTime"]).strftime("%H:%M"),
            "minutes": round(leg["duration"] / 60),
        }
        if not item["walk"]:
            item["line"] = leg.get("routeShortName") or ""
            item["agency"] = leg.get("agencyName") or ""
            item["headsign"] = leg.get("headsign") or ""
            item["tripId"] = leg.get("tripId")
            item["status"], item["statusText"] = label(leg, histories.get(leg.get("tripId")))
        legs.append(item)
    start, end = local(itinerary["startTime"]), local(itinerary["endTime"])
    return {
        "date": start.strftime("%d/%m"),
        "walkMinutes": round(sum(l["duration"] for l in itinerary["legs"] if is_walk(l)) / 60),
        "start": start.strftime("%H:%M"),
        "end": end.strftime("%H:%M"),
        "minutes": round((end - start).total_seconds() / 60),
        "legs": legs,
    }


def better(one, other, mode):
    """Does `one` get there sooner (depart), or let you leave later?"""
    if mode == "depart":
        return local(one["endTime"]) < local(other["endTime"])
    return local(one["startTime"]) > local(other["startTime"])


def search(origin, destination, mode, day, clock, plan=transitous.plan, check=openbus.history):
    query, buffer = build_query(origin, destination, mode, day, clock)
    everything = plan(query)
    if mode == "depart":
        # Fastest = earliest arrival, then the shorter ride.
        everything.sort(key=lambda i: (local(i["endTime"]), i["duration"]))
    else:
        everything.sort(key=lambda i: local(i["startTime"]), reverse=True)
    found = [i for i in everything if fits_limits(i, buffer)][:5]
    # Never hide a clearly better way just because of a few more minutes on foot.
    longer = [
        i for i in everything
        if fits_limits(i, buffer, LONGER_WALK_SECONDS) and not fits_limits(i, buffer)
        and (not found or better(i, found[0], mode))
    ][:3]

    trips = {leg["tripId"] for i in found + longer for leg in i["legs"]
             if not is_walk(leg) and leg.get("tripId")}
    with ThreadPoolExecutor(max_workers=4) as pool:
        histories = dict(zip(trips, pool.map(check, trips)))

    return {
        "routes": [present(i, histories) for i in found],
        "longerWalk": [present(i, histories) for i in longer],
        "buffer": buffer,
        "checkedAt": datetime.now().strftime("%d/%m %H:%M"),
        "friday": datetime.fromisoformat(day).weekday() == FRIDAY,
    }
