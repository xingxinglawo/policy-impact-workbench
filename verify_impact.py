import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from app import app

client = TestClient(app)
DEFAULT = {"before":"2026-05-01","after":"2026-10-01",
           "topics":["retention","delivery","archive","missing"]}


class ImpactTest(unittest.TestCase):
    def test_report_real_mcp_and_fixed_regression(self):
        with patch.dict(os.environ, {"POLICY_MCP_DISABLED":"0"}):
            response = client.post("/api/impact", json=DEFAULT)
            self.assertEqual(response.status_code, 200)
            result = response.json()
            self.assertEqual(result["source_mode"], "mcp")
            self.assertEqual(result["mcp_calls_attempted"], 8)
            self.assertEqual(result["counts"],
                             {"added":1,"retired":1,"revised":1,"unchanged":0,"no_evidence":1})
            check = client.get("/api/impact/evaluate").json()
            self.assertEqual((check["passed"], check["total"]), (4, 4))
            self.assertEqual(check["regressions"], [])

    def test_fallback_is_complete_and_digest_stable(self):
        with patch.dict(os.environ, {"POLICY_MCP_DISABLED":"0"}):
            baseline = client.post("/api/impact", json=DEFAULT).json()
        with patch.dict(os.environ, {"POLICY_MCP_DISABLED":"1"}):
            retry = {**DEFAULT, "topics": [*reversed(DEFAULT["topics"]), "delivery"]}
            fallback = client.post("/api/impact", json=retry).json()
            exported = client.post("/api/impact/report", json=retry)
            self.assertEqual(fallback["source_mode"], "local")
            self.assertEqual(fallback["rows"], baseline["rows"])
            self.assertEqual(fallback["report_id"], baseline["report_id"])
            self.assertEqual(exported.headers["x-report-id"], baseline["report_id"])
            self.assertIn("RET-02", exported.text)
            self.assertIn("filename=", exported.headers["content-disposition"])

    def test_unchanged_and_invalid_range(self):
        response = client.post("/api/impact", json={
            "before":"2026-08-01","after":"2026-09-01","topics":["delivery"]})
        self.assertEqual(response.json()["counts"]["unchanged"], 1)
        invalid = {**DEFAULT, "after": DEFAULT["before"]}
        self.assertEqual(client.post("/api/impact", json=invalid).status_code, 422)
        self.assertEqual(client.post("/api/impact", json={**DEFAULT,"topics":[]}).status_code, 422)
        self.assertEqual(client.get("/impact").status_code, 200)


if __name__ == "__main__":
    unittest.main(verbosity=2)
