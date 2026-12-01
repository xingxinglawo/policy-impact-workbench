"""Compare two dated views of the evidence catalog and produce a replayable report."""
from datetime import date
from hashlib import sha256
import json
from pathlib import Path

from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field, model_validator

from agent import connect_tools, tool
from policy import brief

router = APIRouter()
HERE = Path(__file__).parent
STATUSES = ("added", "retired", "revised", "unchanged", "no_evidence")
EVIDENCE_FIELDS = ("id", "owner", "text", "from", "until")


class ImpactQuery(BaseModel):
    topics: list[str] = Field(min_length=1, max_length=8)
    before: date
    after: date

    @model_validator(mode="after")
    def validate_range(self):
        if self.before >= self.after:
            raise ValueError("before must precede after")
        if any(not topic or len(topic) > 32 or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in topic)
               for topic in self.topics):
            raise ValueError("topics use lowercase ASCII letters, digits and hyphens")
        return self


def evidence(rows):
    return sorted(({key: row[key] for key in EVIDENCE_FIELDS} for row in rows), key=lambda row: row["id"])


def compare(topic, left, right):
    before = evidence(left)
    after = evidence(right)
    by_id = [{row["id"]: row for row in records} for records in (before, after)]
    shared = by_id[0].keys() & by_id[1].keys()
    changed_fields = [
        label for label, key in (("citation", "id"), ("owner", "owner"), ("text", "text"))
        if sorted(row[key] for row in before) != sorted(row[key] for row in after)
        or any(by_id[0][ident][key] != by_id[1][ident][key] for ident in shared)
    ]
    if not (before or after):
        status = "no_evidence"
    elif not before:
        status = "added"
    elif not after:
        status = "retired"
    else:
        status = "revised" if before != after else "unchanged"
        if status == "revised" and any([row[key] for row in before] != [row[key] for row in after]
                                       for key in ("from", "until")):
            changed_fields.append("effective_dates")

    return {"topic": topic, "status": status, "changed_fields": changed_fields,
            "before": before, "after": after}


async def build_report(query):
    topics = sorted(set(query.topics))
    before, after = query.before.isoformat(), query.after.isoformat()
    trace = []
    try:
        async with connect_tools() as session:
            rows = []
            for topic in topics:
                args = {"topic": topic}
                left = await tool(session, "resolve_policy", {**args, "as_of": before}, trace, "rows")
                right = await tool(session, "resolve_policy", {**args, "as_of": after}, trace, "rows")
                rows.append(compare(topic, left["rows"], right["rows"]))
        mode = "mcp"
    except Exception:
        # A partially fetched report is discarded. Both sides of all topics use the same source.
        mode = "local"
        rows = [compare(topic, brief(topic, before), brief(topic, after)) for topic in topics]

    snapshot = {"before": before, "after": after, "rows": rows}
    digest = sha256(json.dumps(snapshot, ensure_ascii=False, separators=(",", ":"),
                               sort_keys=True).encode()).hexdigest()
    return {**snapshot, "report_id": digest, "source_mode": mode,
            "mcp_calls_attempted": len(trace),
            "counts": {status: sum(row["status"] == status for row in rows) for status in STATUSES}}


@router.get("/impact", response_class=HTMLResponse)
def impact_page():
    return (HERE / "impact.html").read_text(encoding="utf-8")


@router.post("/api/impact")
async def impact(query: ImpactQuery):
    return await build_report(query)


@router.post("/api/impact/report")
async def export_impact(query: ImpactQuery):
    report = await build_report(query)
    lines = ["# 制度变更影响报告", "", f"{report['before']} 至 {report['after']}", "",
             f"报告 SHA-256  `{report['report_id']}`", f"取证方式  {report['source_mode']}", ""]
    for row in report["rows"]:
        lines.extend([f"## {row['topic']} · {row['status']}", ""])
        for label, key in (("起始证据", "before"), ("结束证据", "after")):
            citations = ", ".join(item["id"] for item in row[key]) or "无"
            lines.append(f"- {label}  {citations}")
        lines.append("- 变化字段  " + (", ".join(row["changed_fields"]) or "无"))
        lines.append("")
    return Response("\n".join(lines), media_type="text/markdown",
                    headers={"Content-Disposition": 'attachment; filename="policy-impact.md"',
                             "X-Report-Id": report["report_id"]})


@router.get("/api/impact/evaluate")
async def evaluate():
    fixture = json.loads((HERE / "impact_cases.json").read_text(encoding="utf-8"))
    report = await build_report(ImpactQuery(**fixture["query"]))
    failures = []
    for row in report["rows"]:
        actual = [row["status"], [item["id"] for item in row["before"]], [item["id"] for item in row["after"]]]
        expected = fixture["expected"][row["topic"]]
        if actual != expected:
            failures.append({"topic": row["topic"], "expected": expected, "actual": actual})
    return {"passed": len(report["rows"]) - len(failures), "total": len(report["rows"]),
            "regressions": failures, "source_mode": report["source_mode"], "report_id": report["report_id"]}
