"""Read-only local feed for n8n's weekly workflow (self-hosted demo setup).

Launch: AIRBNB360_REPORT_TOKEN=long-random-token uv run python -m workflows.approved_report_server
GET /reports requires Authorization: Bearer <token>. Returns approved runs only.
Never expose this demo feed publicly without HTTPS, authentication and proper access controls.
"""
import hmac
import json
import os
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from workflows.report_store import load_approvals


class ReportHandler(BaseHTTPRequestHandler):
    """Serve the approved report collection, never draft analyses."""
    def do_GET(self):
        if urlsplit(self.path).path != "/reports":
            self.send_error(404, "Unknown route")
            return
        secret = os.getenv("AIRBNB360_REPORT_TOKEN", "")
        submitted = self.headers.get("Authorization", "")
        if not secret or not hmac.compare_digest(submitted, "Bearer " + secret):
            self.send_error(401, "Missing or incorrect report token")
            return
        payload = {
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "reports": load_approvals(),
            "advisory_only": True,
        }
        content = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


def main():
    if not os.getenv("AIRBNB360_REPORT_TOKEN"):
        raise SystemExit("Set AIRBNB360_REPORT_TOKEN before starting the report feed")
    # Bind only to the local computer by default; Docker requires explicit host configuration.
    host = os.getenv("AIRBNB360_REPORT_HOST", "127.0.0.1")
    port = int(os.getenv("AIRBNB360_REPORT_PORT", "8765"))
    print("Approved report feed: http://%s:%s/reports" % (host, port))
    ThreadingHTTPServer((host, port), ReportHandler).serve_forever()


if __name__ == "__main__":
    main()
