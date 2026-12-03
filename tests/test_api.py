import json
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from scooter_rebalance.api import create_server

CASE = json.loads((Path(__file__).resolve().parents[1] / "web" / "demo" / "case.json").read_text(encoding="utf-8-sig"))


class SolverApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = create_server("127.0.0.1", 0)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def request(self, path, payload=None):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            self.base_url + path,
            data=data,
            headers={"Content-Type": "application/json"} if data else {},
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())

    def test_health(self):
        status, payload = self.request("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(payload, {"status": "ok"})

    def test_solve_returns_a_complete_solution(self):
        status, payload = self.request("/api/solve", CASE)
        self.assertEqual(status, 200)
        self.assertTrue(payload["solution"]["routes"])
        self.assertTrue(payload["report"]["complete"])
        self.assertEqual(payload["report"]["unmet_target"], 0)

    def test_invalid_scenario_is_rejected(self):
        status, payload = self.request("/api/solve", {"version": 2})
        self.assertEqual(status, 422)
        self.assertIn("error", payload)

    def test_unknown_path_is_not_found(self):
        status, payload = self.request("/api/nope")
        self.assertEqual(status, 404)
        self.assertIn("error", payload)

    def test_stress_returns_closure_trials(self):
        status, payload = self.request("/api/stress", {"case": CASE, "at_minute": 1.4})
        self.assertEqual(status, 200)
        self.assertEqual(payload["case_id"], CASE["id"])
        self.assertEqual(payload["at_minute"], 1.4)
        self.assertIsInstance(payload["trials"], list)
        self.assertTrue(payload["trials"])

    def test_stress_rejects_invalid_minute(self):
        for bad_minute in (0, -1, True, CASE["deadline_minutes"], "1.4"):
            status, payload = self.request("/api/stress", {"case": CASE, "at_minute": bad_minute})
            self.assertEqual(status, 422)
            self.assertIn("error", payload)

    def test_stress_rejects_missing_case(self):
        status, payload = self.request("/api/stress", {"at_minute": 1.4})
        self.assertEqual(status, 422)
        self.assertIn("error", payload)


if __name__ == "__main__":
    unittest.main()
