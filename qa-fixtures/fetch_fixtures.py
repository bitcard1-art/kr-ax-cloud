"""에이전트 지도 로컬 QA 용 fixture 수집 — 라이브 API 응답을 그대로 떠 둔다.

실행:
    PLATFORM_ADMIN_KEY=... python3 qa-fixtures/fetch_fixtures.py

- 응답에는 실제 고객·전문가 정보가 들어 있으므로 JSON 은 .gitignore 로 저장소에 올리지 않는다.
  (저장소는 public 이다 — 스크립트만 올린다.)
"""
import json
import os
import urllib.request

API = "https://api.aidodo.kr"
KEY = os.environ.get("PLATFORM_ADMIN_KEY", "")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "agentmap")
os.makedirs(OUT, exist_ok=True)

GETS = {
    "catalog": "/v1/cs/catalog",
    "mining": "/v1/platform/mining/status",
    "sales": "/v1/platform/sales/overview",
    "pipeline": "/v1/platform/sales/pipeline",
    "pro": "/v1/platform/pro/experts",
    "cs": "/v1/admin/cs/summary?days=30",
    "pay": "/v1/platform/trace/pay/summary",
    "overview": "/v1/platform/overview",
    "tracegeo": "/v1/admin/trace/geo",
}


def get(path):
    req = urllib.request.Request(API + path, headers={"Accept": "application/json", "X-Admin-Key": KEY})
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.loads(r.read().decode("utf-8"))


for name, path in GETS.items():
    data = get(path)
    with open(os.path.join(OUT, name + ".json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    print(name, "ok")

# MCP tools/list (공개 · 인증 불필요)
body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).encode("utf-8")
req = urllib.request.Request(API + "/mcp", data=body, headers={
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream",
})
with urllib.request.urlopen(req, timeout=30) as r:
    mcp = json.loads(r.read().decode("utf-8"))
with open(os.path.join(OUT, "mcp.json"), "w", encoding="utf-8") as f:
    json.dump(mcp, f, ensure_ascii=False)
print("mcp ok:", len(mcp.get("result", {}).get("tools", [])), "tools")
