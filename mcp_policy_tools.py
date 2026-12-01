"""Three local, read-only MCP tools for the policy evidence assistant."""
from datetime import date
from typing import Any

from mcp.server.fastmcp import FastMCP

from policy import POLICIES, brief

server = FastMCP("portfolio-policy-evidence")

@server.tool()
def resolve_policy(topic: str, as_of: str) -> dict[str, Any]:
    """Return policy rows effective for the requested topic and date."""
    return {"rows": brief(topic, as_of)}

@server.tool()
def resolve_owners(topic: str, as_of: str) -> dict[str, list[str]]:
    """Return owners of the policy revisions effective on the specified date."""
    return {"owners": sorted({row["owner"] for row in brief(topic, as_of)})}

@server.tool()
def compare_prior_revision(topic: str, as_of: str) -> dict[str, Any]:
    """Compare the effective revision to the most recent earlier revision."""
    candidates = brief(topic, as_of)
    if len(candidates) != 1:
        return {"current": None, "prior": None, "changed": None}
    current = candidates[0]
    start = date.fromisoformat(current["from"])
    earlier = [row for row in POLICIES if row["topic"] == topic and date.fromisoformat(row["from"]) < start]
    if not earlier:
        return {"current": current["id"], "prior": None, "changed": None}
    prior = max(earlier, key=lambda row: (date.fromisoformat(row["from"]), row["id"]))
    return {"current": current["id"], "prior": prior["id"], "changed": current["text"] != prior["text"],
            "prior_text": prior["text"], "current_text": current["text"]}

if __name__ == "__main__":
    server.run(transport="stdio")
