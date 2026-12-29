"""Runs the program: a local page that only this computer can reach."""
import json
import threading
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from transit import openbus, search, transitous

PORT = 8765
PAGE = Path(__file__).resolve().parent / "web" / "index.html"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        # Refuse requests that arrived under another site's name.
        if self.headers.get("Host") not in (f"127.0.0.1:{PORT}", f"localhost:{PORT}"):
            return self.reply(403, {"error": "forbidden"})
        url = urlparse(self.path)
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            if url.path == "/":
                return self.send(200, "text/html; charset=utf-8", PAGE.read_bytes())
            if url.path == "/api/places":
                return self.reply(200, {"places": transitous.places(query["q"])})
            if url.path == "/api/search":
                return self.reply(200, search.search(
                    query["from"], query["to"], query["mode"], query["date"],
                    query.get("time") or datetime.now().strftime("%H:%M"),
                    check=lambda trip: None))
            if url.path == "/api/history":
                status, text = search.label({}, openbus.history(query["trip"]))
                return self.reply(200, {"status": status, "statusText": text})
            return self.reply(404, {"error": "not found"})
        except transitous.ServiceError as error:
            return self.reply(502, {"error": str(error)})
        except (KeyError, ValueError):
            return self.reply(400, {"error": "חסר פרט בחיפוש, או שהתקבלה תשובה לא צפויה."})

    def reply(self, status, data):
        self.send(status, "application/json; charset=utf-8",
                  json.dumps(data, ensure_ascii=False).encode("utf-8"))

    def send(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass  # searches are private


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    address = f"http://127.0.0.1:{PORT}/"
    print(f"התוכנה פועלת: {address}   (לסגירה: Ctrl+C)")
    threading.Timer(0.5, webbrowser.open, [address]).start()
    server.serve_forever()
