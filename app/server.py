"""網頁服務：打開 http://localhost:8000 就能跟 IT 小幫手對話。"""
from __future__ import annotations

import json
import traceback

from fastapi import FastAPI
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from app import config
from app.agent import Agent
from app.llm import RealLLM

app = FastAPI(title="IT 服務台 AI 小幫手")
_agent: Agent | None = None


def get_agent() -> Agent:
    global _agent
    if _agent is None:
        _agent = Agent(llm=RealLLM())
    return _agent


class ChatIn(BaseModel):
    message: str
    session_id: str | None = None


class ApproveIn(BaseModel):
    session_id: str
    approved: bool


@app.get("/")
def index():
    return FileResponse(config.ROOT / "app" / "static" / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


def _safe(fn, session_id=None):
    """出錯時把錯誤原因顯示在網頁上，方便除錯（而不是只顯示 500）。"""
    try:
        return fn()
    except Exception as e:
        traceback.print_exc()
        return {"session_id": session_id, "status": "error", "steps": 0,
                "answer": f"系統錯誤（{type(e).__name__}）：{str(e)[:500]}"}


@app.post("/chat")
def chat(body: ChatIn):
    return _safe(lambda: get_agent().run(body.message, session_id=body.session_id), body.session_id)


@app.post("/approve")
def approve(body: ApproveIn):
    return _safe(lambda: get_agent().approve(body.session_id, body.approved), body.session_id)


@app.post("/resume/{session_id}")
def resume(session_id: str):
    return _safe(lambda: get_agent().resume(session_id), session_id)


@app.get("/audit", response_class=PlainTextResponse)
def audit_log(n: int = 30):
    if not config.AUDIT_LOG.exists():
        return "（還沒有紀錄）"
    lines = config.AUDIT_LOG.read_text(encoding="utf-8").strip().splitlines()[-n:]
    return "\n".join(json.dumps(json.loads(x), ensure_ascii=False) for x in lines)
