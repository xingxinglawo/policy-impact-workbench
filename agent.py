"""Drive a read-only evidence workflow using actual MCP JSON-RPC over stdio."""
import os
from pathlib import Path
import sys
from datetime import date
from contextlib import asynccontextmanager

from anyio import fail_after
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from policy import brief

TOOL_FILE = Path(__file__).with_name("mcp_policy_tools.py")

@asynccontextmanager
async def connect_tools():
    if os.getenv("POLICY_MCP_DISABLED") == "1":
        raise OSError("MCP unavailable in demo mode")
    child_env = {name: os.environ[name] for name in ("PYTHONPATH", "PYTHONUTF8", "PYTHONDONTWRITEBYTECODE")
                 if name in os.environ}
    command = StdioServerParameters(command=sys.executable, args=["-B", str(TOOL_FILE)], env=child_env)
    with fail_after(9):
        async with stdio_client(command) as (reader, writer):
            async with ClientSession(reader, writer) as session:
                await session.initialize()
                yield session

async def tool(session, name, arguments, trace, field):
    result = await session.call_tool(name, arguments)
    payload = result.structuredContent
    if result.isError or not isinstance(payload, dict) or field not in payload:
        trace.append({"tool": name, "state": "failed"})
        raise ValueError("MCP tool returned an invalid result")
    trace.append({"tool": name, "state": "ok"})
    return payload

async def run_agent(topic, as_of, compare):
    date.fromisoformat(as_of)
    arguments = {"topic": topic, "as_of": as_of}
    result = {"state": "evidence", "sources": [], "owners": [], "comparison": None, "tool_trace": [],
              "source_mode": "mcp"}
    trace = result["tool_trace"]
    try:
        async with connect_tools() as session:
            evidence = await tool(session, "resolve_policy", arguments, trace, "rows")
            if not isinstance(evidence["rows"], list):
                raise TypeError("Invalid evidence rows")
            result["sources"] = evidence["rows"]
            if not result["sources"]:
                result["state"] = "missing"
                return result
            ownership = await tool(session, "resolve_owners", arguments, trace, "owners")
            result["owners"] = ownership["owners"]
            if compare:
                result["comparison"] = await tool(session, "compare_prior_revision", arguments, trace, "current")
    except Exception:
        # Preserve deterministic evidence if the optional tool transport fails.
        rows = brief(topic, as_of)
        return {**result, "state": "mcp_unavailable", "source_mode":"local",
                "sources": rows, "owners": sorted({row["owner"] for row in rows}),
                "comparison": None,
                "tool_trace": [*trace, {"tool": "local_evidence", "state": "fallback"}]}
    return result
