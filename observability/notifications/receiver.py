import json

from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer


class AlertReceiver(BaseHTTPRequestHandler):

    def do_GET(self):

        if self.path != "/health":
            self.send_error(404)
            return

        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")

    def do_POST(self):

        if self.path != "/alerts":
            self.send_error(404)
            return

        try:
            length = int(
                self.headers.get("Content-Length", "0")
            )

            if not 0 < length <= 1048576:
                self.send_error(400)
                return

            payload = json.loads(
                self.rfile.read(length)
            )

            for alert in payload.get("alerts", []):

                labels = alert.get("labels", {})

                event = {
                    "timestamp": datetime.now(
                        timezone.utc
                    ).isoformat(),
                    "status": alert.get("status"),
                    "alertname": labels.get("alertname"),
                    "severity": labels.get("severity"),
                    "project": labels.get("project"),
                    "starts_at": alert.get("startsAt"),
                    "ends_at": alert.get("endsAt"),
                }

                print(
                    json.dumps(event, ensure_ascii=False),
                    flush=True,
                )

            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"OK")

        except (ValueError, TypeError, AttributeError):
            self.send_error(400)

    def log_message(self, format, *args):
        return


if __name__ == "__main__":

    server = HTTPServer(
        ("127.0.0.1", 9099),
        AlertReceiver,
    )

    print("Alert webhook receiver started", flush=True)

    server.serve_forever()
