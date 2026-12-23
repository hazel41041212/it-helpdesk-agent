"""跟大型語言模型（LLM）溝通的地方。

- RealLLM：真的去呼叫 Gemini（或任何 OpenAI 相容的服務）
- ScriptedLLM：測試用的「假模型」，照劇本回答，CI 不需要網路和金鑰
"""
from __future__ import annotations

import json
from typing import Any

from app import config


class RealLLM:
    def __init__(self) -> None:
        from openai import OpenAI

        if not config.LLM_API_KEY:
            raise RuntimeError("找不到 GEMINI_API_KEY，請在 .env 檔裡設定")
        self.client = OpenAI(base_url=config.LLM_BASE_URL, api_key=config.LLM_API_KEY)
        self.model = config.LLM_MODEL

    min_interval = 0.0  # 兩次呼叫之間至少間隔幾秒（免費額度有每分鐘次數限制）
    _last = 0.0

    def chat(self, messages: list[dict], tools: list[dict]) -> dict:
        import time

        from openai import APIConnectionError, APIStatusError

        wait = self.min_interval - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        for attempt in range(4):
            try:
                resp = self.client.chat.completions.create(
                    model=self.model, messages=messages, tools=tools or None, temperature=0
                )
                break
            except (APIStatusError, APIConnectionError) as e:
                status = getattr(e, "status_code", None)
                # 429 = 超過免費額度；5xx（例如 503）= Google 伺服器暫時忙碌 → 等一下自動重試
                retryable = status is None or status == 429 or status >= 500
                if not retryable or attempt == 3:
                    raise
                time.sleep(10 * (attempt + 1))
        self._last = time.time()
        msg = resp.choices[0].message
        out: dict[str, Any] = {"role": "assistant", "content": msg.content or ""}
        if msg.tool_calls:
            # 用 model_dump 保留模型回傳的所有欄位（Gemini 3 會附上 thought_signature，
            # 下一輪必須原封不動傳回去，否則會出現 400 錯誤）
            calls = []
            for tc in msg.tool_calls:
                d = tc.model_dump(exclude_none=True)
                d["function"]["arguments"] = d["function"].get("arguments") or "{}"
                calls.append(d)
            out["tool_calls"] = calls
        return out


class ScriptedLLM:
    """照順序吐出事先寫好的回覆。每個回覆可以是文字，或是 ("tool", 名稱, 參數)。"""

    def __init__(self, script: list) -> None:
        self.script = list(script)
        self.calls = 0

    def chat(self, messages: list[dict], tools: list[dict]) -> dict:
        self.calls += 1
        if not self.script:
            return {"role": "assistant", "content": "（劇本用完了）"}
        item = self.script.pop(0)
        if isinstance(item, tuple) and item[0] == "tool":
            _, name, args = item
            return {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "id": f"call_{self.calls}",
                        "type": "function",
                        "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)},
                    }
                ],
            }
        return {"role": "assistant", "content": str(item)}
