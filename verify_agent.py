import asyncio
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from app import app
from agent import connect_tools, run_agent

class AgentTests(unittest.TestCase):
    def test_sdk_lists_only_read_only_policy_tools(self):
        async def names():
            async with connect_tools() as session:
                return {item.name for item in (await session.list_tools()).tools}
        self.assertEqual(asyncio.run(names()), {"resolve_policy", "resolve_owners", "compare_prior_revision"})

    def test_fixture_evaluation_through_public_api(self):
        sample = json.loads(Path(__file__).with_name("Agent评测样例.json").read_text(encoding="utf-8"))
        with TestClient(app) as client:
            for case in sample:
                with self.subTest(case=case["id"]):
                    response = client.post("/api/assistant", json=case["query"])
                    self.assertEqual(response.status_code, 200)
                    result = response.json()
                    expected = case["expected"]
                    self.assertEqual(result["source_mode"], "mcp")
                    self.assertEqual(result["state"], expected["state"])
                    self.assertEqual([row["id"] for row in result["sources"]], expected["ids"])
                    self.assertEqual([x["tool"] for x in result["tool_trace"]], expected["tools"])
                    self.assertTrue(all(x["state"] == "ok" for x in result["tool_trace"]))
                    comparison = result["comparison"] or {}
                    self.assertEqual(comparison.get("prior"), expected["prior"])
                    self.assertEqual(comparison.get("changed"), expected["changed"])

    def test_transport_fallback_preserves_evidence(self):
        with patch.dict("os.environ", {"POLICY_MCP_DISABLED": "1"}):
            result = asyncio.run(run_agent("retention", "2026-10-01", True))
        self.assertEqual(result["state"], "mcp_unavailable")
        self.assertEqual(result["source_mode"], "local")
        self.assertEqual([row["id"] for row in result["sources"]], ["RET-02"])
        self.assertEqual(result["owners"], ["Platform Records"])
        self.assertEqual(result["tool_trace"], [{"tool": "local_evidence", "state": "fallback"}])

    def test_invalid_date_and_legacy_routes(self):
        with TestClient(app) as client:
            self.assertEqual(client.get("/").status_code, 200)
            self.assertEqual(client.post("/api/assistant", json={
                "topic":"retention","as_of":"2026-02-30","compare":True}).status_code, 422)
            self.assertEqual(client.post("/api/brief", json={
                "topic":"retention","as_of":"2026-10-01"}).json()["tool"]["owners"], ["Platform Records"])

if __name__ == "__main__":
    unittest.main(verbosity=2)
