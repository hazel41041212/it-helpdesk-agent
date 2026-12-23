"""確認網頁 API 的「確認 → 同意」流程可以走完。"""
from fastapi.testclient import TestClient

from app import server
from tests.test_agent import make


def test_chat_approve_flow(monkeypatch):
    agent = make([("tool", "get_service_status", {"service": "vpn"}),
                  ("tool", "restart_service", {"service": "vpn"}), "VPN 已重啟"])
    monkeypatch.setattr(server, "get_agent", lambda: agent)
    c = TestClient(server.app)
    assert c.get("/").status_code == 200
    r = c.post("/chat", json={"message": "VPN 掛了幫我處理"}).json()
    assert r["status"] == "waiting_approval"
    r = c.post("/approve", json={"session_id": r["session_id"], "approved": True}).json()
    assert r["status"] == "done" and "重啟" in r["answer"]
    assert "restart_service" in c.get("/audit").text
