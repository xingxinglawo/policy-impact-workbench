"""Policy workbench with dated retrieval, a catalog tool and optional LLM summary."""
import asyncio
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from policy import brief, catalog
from impact import router as impact_router

app = FastAPI()
app.include_router(impact_router)

class Lookup(BaseModel):
    topic: str
    as_of: str

def summarize(evidence, owner):
    endpoint = os.getenv("MODEL_URL")
    if not endpoint:
        return None
    request = Request(endpoint, json.dumps({
        "model":os.getenv("MODEL_NAME","local"), "max_tokens":75, "temperature":0,
        "messages":[{"role":"system","content":"Summarize these internal records in one English sentence. Keep all numbers."},
                    {"role":"user","content":json.dumps({"records":evidence,"owners":owner})}]
    }).encode(), {"Content-Type":"application/json"})
    with urlopen(request, timeout=15) as response:
        return json.load(response)["choices"][0]["message"]["content"]

@app.get("/", response_class=HTMLResponse)
def page():
    return Path(__file__).with_name("index.html").read_text(encoding="utf-8")

@app.post("/api/brief")
def lookup(query: Lookup):
    try:
        rows = brief(query.topic, query.as_of)
    except ValueError as error:
        raise HTTPException(422,"Invalid date") from error
    if not rows:
        return {"state":"missing", "sources":[], "summary":None, "tool":None}
    owner = catalog(query.topic)
    state = "evidence"
    try:
        summary = summarize(rows, owner)
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        summary = None
        state = "model_unavailable"
    return {"state":state, "sources":rows, "summary":summary, "tool":{"name":"catalog","owners":owner}}


class AssistantQuery(Lookup):
    compare: bool = True

@app.post("/api/assistant")
async def assistant(query: AssistantQuery):
    from agent import run_agent

    try:
        result = await run_agent(query.topic, query.as_of, query.compare)
    except ValueError as error:
        raise HTTPException(422,"Invalid date") from error
    result["summary"] = None
    if result["sources"]:
        try:
            result["summary"] = await asyncio.to_thread(summarize, result["sources"], result["owners"])
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            result["model_state"] = "unavailable"
    return result
