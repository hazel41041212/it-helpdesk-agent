# AGENTS.md — 給 coding agent 的專案說明

## 專案是什麼
IT 服務台 AI Agent。Python 3.11、FastAPI、自建 agent loop、自建 MCP server（FastMCP, stdio）、Chroma 向量庫、Gemini（OpenAI 相容端點）。

## 重要檔案
- `app/agent.py`：Agent loop。修改時必須保留：權限檢查（`policy.yaml`）、`MAX_STEPS` 步數上限、每步 `save_state()`、每次工具呼叫 `audit()`。
- `mcp_server/rag_server.py`：MCP 工具 `search_runbook`，回傳內容必須包含 `[來源：檔名]`。
- `policy.yaml`：工具權限。新增工具時一定要在這裡登記，沒登記的工具會被拒絕。
- `skills/helpdesk_skill.md`：`USE_SKILL=true` 時加入 system prompt。
- `eval/questions.jsonl`：10 題評估集。**不要為了讓分數變高而修改題目或標準答案。**

## 開發規則
1. 測試不可呼叫外部 API：用 `app.llm.ScriptedLLM` 和 `EMBED_BACKEND=fake`。
2. 跑測試：`pytest -v`（或 `docker compose run --rm -e EMBED_BACKEND=fake agent pytest -v`）。
3. 不要把 `.env` 或任何 API key 寫進程式或 commit。
4. 新增會修改系統狀態的工具，權限一律設為 `ask`。
5. 使用者介面與文件使用繁體中文。

## 常用指令
- 啟動：`docker compose up --build`
- 評估：`python -m eval.run_eval --tag <名稱> --skill on|off`
