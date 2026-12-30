"""Watches the regular trips and pops a Windows notification when it is time to leave."""
import os
import subprocess
import time
from datetime import datetime, timedelta

from . import saved, search

LOOK_AHEAD = timedelta(hours=4)
REFRESH = timedelta(minutes=15)

# The texts travel in environment variables, so they are never run as code.
SCRIPT = """
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$icon = New-Object System.Windows.Forms.NotifyIcon
$icon.Icon = [System.Drawing.SystemIcons]::Information
$icon.Visible = $true
$icon.ShowBalloonTip(20000, $env:ALERT_TITLE, $env:ALERT_TEXT, 'Info')
Start-Sleep -Seconds 20
$icon.Dispose()
"""


def notify(title, text):
    subprocess.Popen(
        ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", SCRIPT],
        env={**os.environ, "ALERT_TITLE": title, "ALERT_TEXT": text},
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def next_arrival(trip, now):
    """The next time this trip has to arrive, today or later."""
    hour, minute = map(int, trip["arrive"].split(":"))
    for ahead in range(8):
        moment = (now + timedelta(days=ahead)).replace(hour=hour, minute=minute, second=0, microsecond=0)
        if moment > now and moment.weekday() in trip["days"]:
            return moment


def find_departure(trip, arrival, search_routes=search.search):
    """The latest way that still arrives on time, or None."""
    result = search_routes(trip["from"], trip["to"], "arrive",
                           arrival.strftime("%Y-%m-%d"), arrival.strftime("%H:%M"))
    # The walking limit comes first; more walking is used only when there is no other way.
    routes = result["routes"] or result["longerWalk"]
    if not routes:
        return None
    route = routes[0]
    leave = datetime.strptime(f"{arrival.year}/{route['date']} {route['start']}", "%Y/%d/%m %H:%M")
    if leave > arrival:  # left in December to arrive in January
        leave = leave.replace(year=leave.year - 1)
    rides = [leg for leg in route["legs"] if not leg["walk"]]
    text = " ואז ".join(
        f"קו {r['line']} מ{r['from']} ב-{r['start']}" if r["line"] else f"רכבת מ{r['from']} ב-{r['start']}"
        for r in rides)
    if route["walkMinutes"] > search.MAX_WALK_SECONDS // 60:
        text += f". שים לב: {route['walkMinutes']} דקות הליכה"
    if any(r["status"] in ("doubt", "planned") for r in rides):
        text += ". לא כל הקווים אומתו"
    if result["routes"] and result["longerWalk"]:
        other = result["longerWalk"][0]
        text += f". עם {other['walkMinutes']} דקות הליכה אפשר לצאת ב-{other['start']}"
    return {"leave": leave, "text": text}


def due(state, trip, now, find=find_departure):
    """Returns the notifications to show now. `state` remembers what was already said."""
    arrival = next_arrival(trip, now)
    if not arrival or arrival - now > LOOK_AHEAD:
        return []
    entry = state.setdefault((trip["id"], arrival), {"said": set(), "at": None, "found": None})
    if entry["at"] is None or now - entry["at"] >= REFRESH:
        try:
            entry["found"] = find(trip, arrival)
            entry["at"] = now
            entry["failed"] = False
        except Exception as error:  # the watcher must keep running
            entry["at"] = now
            entry["failed"] = True
            print(f"alert check failed: {error!r}")

    said, found, name = entry["said"], entry["found"], trip["name"]
    messages = []

    def say(key, title, text):
        if key not in said:
            said.add(key)
            messages.append((title, text))

    if not found:
        if entry.get("failed"):
            say("failed", f"{name}: לא הצלחתי לבדוק", "בדוק בעצמך, השירות לא ענה.")
        else:
            say("none", f"{name}: לא נמצא מסלול", f"אין מסלול שמגיע עד {trip['arrive']} בגבולות שלך.")
        return messages

    minutes = (found["leave"] - now).total_seconds() / 60
    if minutes < -2:
        return messages
    at = found["leave"].strftime("%H:%M")
    if minutes <= 1:
        say("now", f"{name}: צא עכשיו", found["text"])
        said.add("soon")
    elif minutes <= trip["lead"]:
        say("soon", f"{name}: צא בעוד {round(minutes)} דקות ({at})", found["text"])
    if "soon" in said and "now" not in said:
        previous = entry.get("announced")
        if previous and previous != at:
            messages.append((f"{name}: שעת היציאה השתנתה ל-{at}", found["text"]))
        entry["announced"] = at
    return messages


def watch(pause=30):
    state = {}
    while True:
        try:
            for trip in saved.load():
                for title, text in due(state, trip, datetime.now()):
                    notify(title, text)
        except Exception as error:
            print(f"alert watcher: {error!r}")
        time.sleep(pause)
