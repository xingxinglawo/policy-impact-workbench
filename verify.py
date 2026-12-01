import os
from fastapi.testclient import TestClient
from app import app
client = TestClient(app)

def call(day):
    response=client.post("/api/brief",json={"topic":"retention","as_of":day})
    assert response.status_code==200
    return response.json()

assert client.get("/").status_code==200
assert call("2026-09-30")["sources"][0]["id"]=="RET-01"
new=call("2026-10-01")
assert new["sources"][0]["id"]=="RET-02" and new["tool"]["owners"]==["Platform Records"]
assert call("2025-12-31")["state"]=="missing"
if os.environ.get("VERIFY_LIVE_MODEL"):
    assert new["summary"] and isinstance(new["summary"],str),new
    print("PASS: live local model returned a summary")
os.environ["MODEL_URL"]="http://127.0.0.1:1/v1/chat/completions"
fallback=call("2026-10-01")
assert fallback["state"]=="model_unavailable" and fallback["sources"][0]["id"]=="RET-02"
print("PASS: date boundary, missing evidence, catalog tool, failure fallback, web route")
