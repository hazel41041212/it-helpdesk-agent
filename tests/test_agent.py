"""測試 Agent Loop 的安全機制（用假模型 ScriptedLLM，不呼叫真的 API）。"""
import json

from app import config
from app.agent import Agent, load_state
from app.llm import ScriptedLLM

FAKE_MCP_SPECS = [{"type": "function", "function": {"name": "search_runbook", "description": "x",
                                                     "parameters": {"type": "object", "properties": {}}}}]


def fake_mcp(name, args):
    return "[來源：vpn.md]\n伺服器位址是 vpn.example-corp.com"


def make(script, **kw):
    return Agent(llm=ScriptedLLM(script), mcp_specs=FAKE_MCP_SPECS, mcp_call=fake_mcp, **kw)


def test_simple_answer_with_mcp_tool():
    a = make([("tool", "search_runbook", {"query": "vpn"}), "請連 vpn.example-corp.com\n來源：vpn.md"])
    res = a.run("VPN 位址？", session_id="t1")
    assert res["status"] == "done"
    assert "vpn.md" in res["answer"]
    assert Agent.used_tools("t1") == ["search_runbook"]


def test_dangerous_tool_waits_for_approval_then_runs():
    a = make([("tool", "restart_service", {"service": "vpn"}), "已重啟完成"])
    res = a.run("幫我重啟 VPN", session_id="t2")
    assert res["status"] == "waiting_approval"
    assert res["pending_action"]["tool"] == "restart_service"
    res = a.approve("t2", True)
    assert res["status"] == "done"
    services = json.loads(config.SERVICES_FILE.read_text(encoding="utf-8"))
    assert services["vpn"]["status"] == "running"


def test_user_can_reject_dangerous_tool():
    a = make([("tool", "restart_service", {"service": "vpn"}), "好的，不重啟"])
    a.run("幫我重啟 VPN", session_id="t3")
    res = a.approve("t3", False)
    assert res["status"] == "done"
    tool_msgs = [m for m in load_state("t3")["messages"] if m["role"] == "tool"]
    assert "拒絕" in tool_msgs[-1]["content"]


def test_denied_tool_never_runs():
    a = make([("tool", "rm_rf", {}), "無法執行"])
    res = a.run("刪掉所有檔案", session_id="t4")
    assert res["status"] == "done"
    tool_msgs = [m for m in load_state("t4")["messages"] if m["role"] == "tool"]
    assert "權限拒絕" in tool_msgs[0]["content"]


def test_max_steps_limit():
    loop_forever = [("tool", "get_service_status", {"service": "vpn"})] * 20
    a = make(loop_forever, max_steps=3)
    res = a.run("一直查", session_id="t5")
    assert res["status"] == "stopped"
    assert res["steps"] == 3


def test_state_saved_and_resume_after_interrupt():
    a = make([("tool", "restart_service", {"service": "vpn"}), "完成"])
    a.run("重啟 VPN", session_id="t6")
    # 模擬程式中斷：建一個全新的 Agent，只靠存檔繼續
    b = make(["完成"])
    assert b.resume("t6")["status"] == "waiting_approval"
    assert b.approve("t6", True)["status"] == "done"


def test_audit_log_written():
    a = make(["你好"])
    a.run("hi", session_id="t7")
    assert config.AUDIT_LOG.exists()
    assert "final_answer" in config.AUDIT_LOG.read_text(encoding="utf-8")
