"""自建 Agent Loop（S1 的核心）。

流程：模型想一下 → 想用工具 → 先檢查權限 → 執行工具 → 把結果給模型 → 再想……
直到模型給出最後答案，或是到達步數上限 MAX_STEPS 為止。

安全機制：
1. 權限：policy.yaml 決定 allow / ask / deny
2. 危險工具（ask）會暫停，等使用者按「同意」或「拒絕」
3. 步數上限：避免 AI 無限繞圈
4. 每一步都存檔（runtime/state/），中斷後可以續跑
5. 每次用工具都寫稽核紀錄（runtime/audit.jsonl）
"""
from __future__ import annotations

import json
import time
import uuid
from typing import Callable

from app import config
from app.local_tools import LOCAL_TOOL_SPECS, LOCAL_TOOLS
from app.policy import decide, load_policy

BASE_PROMPT = """你是公司的 IT 服務台小幫手，負責協助員工處理電腦與網路問題。
你可以使用工具查詢 IT 手冊、查詢服務狀態、重啟服務。
請用繁體中文、簡短清楚地回答。"""

MAX_TOOL_OUTPUT = 3000


def system_prompt() -> str:
    prompt = BASE_PROMPT
    if config.USE_SKILL and config.SKILL_FILE.exists():
        prompt += "\n\n# 必須遵守的工作規則（Skill）\n" + config.SKILL_FILE.read_text(encoding="utf-8")
    return prompt


# ---------- 存檔與稽核 ----------
def _state_path(session_id: str):
    return config.STATE_DIR / f"{session_id}.json"


def save_state(state: dict) -> None:
    config.STATE_DIR.mkdir(parents=True, exist_ok=True)
    path = _state_path(state["session_id"])
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)  # 原子寫入：避免寫到一半當機留下壞掉的檔案


def load_state(session_id: str) -> dict | None:
    path = _state_path(session_id)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def audit(event: dict) -> None:
    config.AUDIT_LOG.parent.mkdir(parents=True, exist_ok=True)
    event = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), **event}
    with open(config.AUDIT_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


# ---------- Agent ----------
class Agent:
    def __init__(
        self,
        llm,
        mcp_specs: list[dict] | None = None,
        mcp_call: Callable[[str, dict], str] | None = None,
        policy: dict | None = None,
        auto_approve: bool | None = None,
        max_steps: int | None = None,
    ) -> None:
        """auto_approve：None = 遇到危險工具就暫停問人；True/False = 自動同意/拒絕（跑評估時用）。"""
        self.llm = llm
        self.policy = policy if policy is not None else load_policy()
        self.auto_approve = auto_approve
        self.max_steps = max_steps or config.MAX_STEPS
        if mcp_specs is None or mcp_call is None:
            from app.mcp_client import call_mcp_tool, list_mcp_tools

            mcp_specs = list_mcp_tools() if mcp_specs is None else mcp_specs
            mcp_call = mcp_call or call_mcp_tool
        self.mcp_names = {t["function"]["name"] for t in mcp_specs}
        self.mcp_call = mcp_call
        self.tool_specs = mcp_specs + LOCAL_TOOL_SPECS

    # ---- 對外的兩個入口 ----
    def run(self, user_text: str, session_id: str | None = None) -> dict:
        session_id = session_id or uuid.uuid4().hex[:8]
        state = load_state(session_id) or {
            "session_id": session_id,
            "messages": [{"role": "system", "content": system_prompt()}],
            "steps": 0,
            "status": "running",
            "pending": [],
            "final": None,
        }
        state["messages"].append({"role": "user", "content": user_text})
        state["status"], state["steps"], state["final"] = "running", 0, None
        save_state(state)
        audit({"session": session_id, "event": "user_message", "text": user_text})
        return self._loop(state)

    def approve(self, session_id: str, approved: bool) -> dict:
        state = load_state(session_id)
        if not state or state["status"] != "waiting_approval":
            return {"session_id": session_id, "status": "error", "answer": "這個對話目前沒有等待確認的動作。"}
        first = state["pending"][0]
        self._handle_one(state, first, approved=approved)
        state["pending"] = state["pending"][1:]
        state["status"] = "running"
        save_state(state)
        if self._process_pending(state) == "waiting":
            return self._result(state)
        return self._loop(state)

    def resume(self, session_id: str) -> dict:
        """中斷後續跑：讀回存檔，從上次停下的地方繼續。"""
        state = load_state(session_id)
        if not state:
            return {"session_id": session_id, "status": "error", "answer": "找不到這個對話的存檔。"}
        if state["status"] in ("waiting_approval", "done", "stopped"):
            return self._result(state)
        if self._process_pending(state) == "waiting":
            return self._result(state)
        return self._loop(state)

    # ---- 內部流程 ----
    def _loop(self, state: dict) -> dict:
        while state["steps"] < self.max_steps:
            reply = self.llm.chat(state["messages"], self.tool_specs)
            state["steps"] += 1
            state["messages"].append(reply)
            calls = reply.get("tool_calls") or []
            if not calls:
                state["status"], state["final"] = "done", reply.get("content", "")
                save_state(state)
                audit({"session": state["session_id"], "event": "final_answer", "steps": state["steps"]})
                return self._result(state)
            state["pending"] = calls
            save_state(state)
            if self._process_pending(state) == "waiting":
                return self._result(state)
        state["status"] = "stopped"
        state["final"] = f"已達步數上限（{self.max_steps} 步），為了安全先停下來，請轉給 IT 人員處理。"
        save_state(state)
        audit({"session": state["session_id"], "event": "max_steps_reached"})
        return self._result(state)

    def _process_pending(self, state: dict) -> str:
        while state["pending"]:
            call = state["pending"][0]
            name = call["function"]["name"]
            level = decide(self.policy, name)
            if level == "ask" and self.auto_approve is None:
                state["status"] = "waiting_approval"
                save_state(state)
                audit({"session": state["session_id"], "event": "approval_requested", "tool": name,
                       "args": call["function"]["arguments"]})
                return "waiting"
            approved = self.auto_approve if level == "ask" else None
            self._handle_one(state, call, approved=approved)
            state["pending"] = state["pending"][1:]
            save_state(state)
        return "ok"

    def _handle_one(self, state: dict, call: dict, approved: bool | None) -> None:
        name = call["function"]["name"]
        try:
            args = json.loads(call["function"]["arguments"] or "{}")
        except json.JSONDecodeError:
            args = {}
        level = decide(self.policy, name)
        if level == "deny":
            output, outcome = f"權限拒絕：工具 {name} 不允許使用。", "denied_by_policy"
        elif level == "ask" and not approved:
            output, outcome = f"使用者拒絕執行 {name}。請改用其他方式協助，或建議聯絡 IT 人員。", "rejected_by_user"
        else:
            try:
                if name in self.mcp_names:
                    output = self.mcp_call(name, args)
                elif name in LOCAL_TOOLS:
                    output = LOCAL_TOOLS[name](**args)
                else:
                    output = f"沒有叫做 {name} 的工具。"
                outcome = "approved_and_executed" if level == "ask" else "executed"
            except Exception as e:  # 工具出錯也要讓模型知道，而不是整個程式當掉
                output, outcome = f"工具執行錯誤：{e}", "error"
        state["messages"].append({"role": "tool", "tool_call_id": call["id"], "content": output[:MAX_TOOL_OUTPUT]})
        audit({"session": state["session_id"], "event": "tool_call", "tool": name, "args": args,
               "permission": level, "outcome": outcome})

    @staticmethod
    def _result(state: dict) -> dict:
        out = {"session_id": state["session_id"], "status": state["status"], "steps": state["steps"],
               "answer": state.get("final")}
        if state["status"] == "waiting_approval":
            call = state["pending"][0]
            out["pending_action"] = {"tool": call["function"]["name"],
                                     "args": json.loads(call["function"]["arguments"] or "{}")}
        return out

    @staticmethod
    def used_tools(state_or_session) -> list[str]:
        state = load_state(state_or_session) if isinstance(state_or_session, str) else state_or_session
        names = []
        for m in state["messages"]:
            for c in m.get("tool_calls") or []:
                names.append(c["function"]["name"])
        return names
