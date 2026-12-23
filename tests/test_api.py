import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from app.db import JobStore
from app.seed import seed_demo_data
from app.server import is_authorized, make_handler

TOKEN = {"X-Demo-Token": "demo-token", "Content-Type": "application/json"}


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = JobStore(":memory:")
        seed_demo_data(cls.store)
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(cls.store))
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.store.close()

    def call(self, method, path, body=None, headers=None):
        req = urllib.request.Request(
            self.base + path, method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers=headers or {})
        try:
            with urllib.request.urlopen(req) as res:
                return res.status, json.loads(res.read())
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read())

    def test_health_and_stats(self):
        status, body = self.call("GET", "/api/health")
        self.assertEqual((status, body["status"]), (200, "ok"))
        status, body = self.call("GET", "/api/stats")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(body["total"], 8)
        self.assertIn("response_rate", body)

    def test_list_filter_via_query_params(self):
        status, body = self.call("GET", "/api/applications?status=interview")
        self.assertEqual(status, 200)
        self.assertTrue(all(a["status"] == "interview" for a in body["applications"]))
        status, _ = self.call("GET", "/api/applications?status=bogus")
        self.assertEqual(status, 400)

    def test_write_requires_demo_token(self):
        status, _ = self.call("POST", "/api/applications",
                              {"company": "X (fictional)", "role": "Y"},
                              {"Content-Type": "application/json"})
        self.assertEqual(status, 401)
        self.assertFalse(is_authorized({"X-Demo-Token": "wrong"}))
        self.assertTrue(is_authorized({"X-Demo-Token": "demo-token"}))

    def test_full_crud_cycle(self):
        status, created = self.call("POST", "/api/applications",
                                    {"company": "CRUD Co (fictional)", "role": "Tester",
                                     "status": "applied"}, TOKEN)
        self.assertEqual(status, 201)
        app_id = created["id"]
        status, fetched = self.call("GET", f"/api/applications/{app_id}")
        self.assertEqual((status, fetched["company"]), (200, "CRUD Co (fictional)"))
        status, updated = self.call("PUT", f"/api/applications/{app_id}",
                                    {"status": "screening"}, TOKEN)
        self.assertEqual((status, updated["status"]), (200, "screening"))
        status, _ = self.call("DELETE", f"/api/applications/{app_id}", headers=TOKEN)
        self.assertEqual(status, 200)
        status, _ = self.call("GET", f"/api/applications/{app_id}")
        self.assertEqual(status, 404)

    def test_validation_error_is_400(self):
        status, body = self.call("POST", "/api/applications", {"role": "No company"}, TOKEN)
        self.assertEqual(status, 400)
        self.assertIn("company", body["error"])

    def test_frontend_is_served(self):
        with urllib.request.urlopen(self.base + "/") as res:
            html = res.read().decode()
        self.assertIn("Job Application Tracker", html)
        with urllib.request.urlopen(self.base + "/app.js") as res:
            self.assertIn("/api/applications", res.read().decode())

    def test_unknown_route_404(self):
        status, _ = self.call("GET", "/api/nope")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
