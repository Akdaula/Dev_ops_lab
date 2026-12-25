"""A dependency-free local training service; not a production web server."""
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

class ServiceState:
    def __init__(self, version="dev", fail=False):
        self.version, self.fail = version, fail
        self.requests = self.errors = 0
        self.lock = threading.Lock()

    def response(self, path):
        if path == "/healthz":
            return (503 if self.fail else 200), {"status": "unhealthy" if self.fail else "ok", "version": self.version}
        if path == "/api/status":
            with self.lock:
                self.requests += 1
                if self.fail:
                    self.errors += 1
            return (503 if self.fail else 200), {"service": "Campus Status", "status": "degraded" if self.fail else "operational", "version": self.version}
        return 404, {"error": "not found"}

    def metrics(self):
        with self.lock:
            return ("# HELP campus_api_requests_total Total API requests.\n"
                    "# TYPE campus_api_requests_total counter\n"
                    f"campus_api_requests_total {self.requests}\n"
                    "# HELP campus_api_errors_total API requests returning 503.\n"
                    "# TYPE campus_api_errors_total counter\n"
                    f"campus_api_errors_total {self.errors}\n").encode()

def make_server(host, port, state):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = urlsplit(self.path).path
            if path == "/metrics":
                status, body, content_type = 200, state.metrics(), "text/plain; version=0.0.4"
            else:
                status, data = state.response(path)
                body, content_type = json.dumps(data).encode(), "application/json"
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, _format, *args):
            # Do not log query parameters or arbitrary request text.
            print(json.dumps({"event": "request", "path": urlsplit(self.path).path,
                              "client": self.client_address[0], "http_status": str(args[1])}), flush=True)

    return ThreadingHTTPServer((host, port), Handler)

if __name__ == "__main__":
    state = ServiceState(os.environ.get("APP_VERSION", "dev"), os.environ.get("DEMO_FAIL") == "1")
    server = make_server(os.environ.get("HOST", "127.0.0.1"), int(os.environ.get("PORT", "8080")), state)
    print(json.dumps({"event": "startup", "version": state.version, "demo_fail": state.fail}), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
