import unittest
from app.server import ServiceState

class ServiceTests(unittest.TestCase):
    def test_healthy(self):
        state = ServiceState("1.0.0")
        self.assertEqual(state.response("/healthz"), (200, {"status": "ok", "version": "1.0.0"}))

    def test_api(self):
        status, body = ServiceState("1.0.0").response("/api/status")
        self.assertEqual(status, 200)
        self.assertEqual(body["version"], "1.0.0")

    def test_failure(self):
        state = ServiceState("1.1.0", True)
        self.assertEqual(state.response("/healthz")[0], 503)
        self.assertEqual(state.response("/api/status")[0], 503)
        self.assertIn(b"campus_api_errors_total 1", state.metrics())

    def test_counter(self):
        state = ServiceState()
        state.response("/api/status")
        state.response("/healthz")
        self.assertIn(b"campus_api_requests_total 1", state.metrics())
        self.assertIn(b"campus_api_errors_total 0", state.metrics())

    def test_unknown_path(self):
        self.assertEqual(ServiceState().response("/unknown")[0], 404)
