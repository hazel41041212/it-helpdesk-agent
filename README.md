# IT 服務台 AI 小幫手（可自我改進的企業 AI Agent 平台）

> 期末專案・路線 A｜企業情境：**IT 維運服務台**

員工用文字回報 IT 問題（VPN 連不上、印表機卡紙、帳號被鎖……），AI 小幫手會：

1. **查 IT 手冊**：透過自建 **MCP server** 的 RAG 工具，回答時附上來源檔名
2. **查服務狀態**：看 vpn、email、printer 等服務是不是壞了（模擬資料）
3. **重啟服務**：危險動作，網頁上會跳出「同意／拒絕」，**人按同意才執行**
4. 每一步都**存檔**（可續跑）、每次用工具都寫進**稽核紀錄**

---

## 一行指令啟動

```bash
# 第一次使用：先把 .env.example 複製成 .env，填入你的 Gemini API key
docker compose up --build
```

啟動後打開瀏覽器：**http://localhost:8000**


---

## 架構圖

```mermaid
flowchart LR
    U[使用者<br>瀏覽器 localhost:8000] -->|提問 / 同意或拒絕| S[FastAPI 網頁服務<br>app/server.py]
    S --> A[自建 Agent Loop<br>app/agent.py]
    A <-->|chat + tool calling| L[Gemini API<br>免費額度]
    A --> P{權限檢查<br>policy.yaml}
    P -->|allow| M[MCP client<br>app/mcp_client.py]
    M -->|MCP 協定 stdio| R[自建 MCP server<br>mcp_server/rag_server.py<br>工具：search_runbook]
    R --> V[(Chroma 向量庫<br>10 份 IT 手冊)]
    P -->|allow| T1[get_service_status]
    P -->|ask → 人確認| T2[restart_service]
    P -->|deny| X[拒絕執行]
    A --> ST[(對話存檔<br>runtime/state)]
    A --> AU[(稽核紀錄<br>runtime/audit.jsonl)]
    SK[Skill 規則<br>skills/helpdesk_skill.md] -.自我改進.-> A
```

**Agent Loop 流程：** 模型思考 → 要用工具 → 檢查權限 → 執行（或等人確認）→ 結果交給模型 → 再思考……直到給出答案，或到達步數上限 `MAX_STEPS=8`。

---

## 評分對照表

| 代碼 | 項目 | 程式／設定 | 證據（截圖與檔案） |
|---|---|---|---|
| **S1** | Agent 與工具 | 自建迴圈 [app/agent.py](app/agent.py)；3 個工具，其中 `search_runbook` 透過自建 MCP server [mcp_server/rag_server.py](mcp_server/rag_server.py)；步數上限 `MAX_STEPS=8`（[app/config.py](app/config.py)）；危險工具人工確認 [policy.yaml](policy.yaml)；測試 [tests/test_agent.py](tests/test_agent.py) | [s1_answer_with_source.png](docs/evidence/s1_answer_with_source.png)、[s1_approval.png](docs/evidence/s1_approval.png)、[s1_full_flow.png](docs/evidence/s1_full_flow.png)、[s1_audit.png](docs/evidence/s1_audit.png) |
| **S2** | RAG 與小型評估 | Chroma 向量庫＋引用來源 [mcp_server/rag.py](mcp_server/rag.py)；10 題評估集 [eval/questions.jsonl](eval/questions.jsonl)；評估腳本 [eval/run_eval.py](eval/run_eval.py) | [docs/EVAL.md](docs/EVAL.md)（正確率 90%、引用率 56%）、[eval_before.png](docs/evidence/eval_before.png)、[eval_before.json](docs/evidence/eval_before.json) |
| **S3** | 一次自我改進 | 失敗案例 → Skill 規則 [skills/helpdesk_skill.md](skills/helpdesk_skill.md) | [docs/EVAL.md](docs/EVAL.md)（正確率 90%→100%、引用率 56%→100%）、[eval_after.png](docs/evidence/eval_after.png)、[eval_after.json](docs/evidence/eval_after.json) |
| **S4** | 容器化與 CI | [compose.yaml](compose.yaml)、[Dockerfile](Dockerfile)、[.github/workflows/ci.yml](.github/workflows/ci.yml) | [s4_ci_green.png](docs/evidence/s4_ci_green.png)、GitHub Actions 頁面 |
| **S5** | 文件 | 本 README（啟動步驟、架構圖、評分對照）；[docs/GOVERNANCE.md](docs/GOVERNANCE.md)；[AGENTS.md](AGENTS.md)；[docs/AI_USAGE.md](docs/AI_USAGE.md)；[CONTRIBUTIONS.md](CONTRIBUTIONS.md) | — |
| **S6** | 發表 | Demo 腳本與 Q&A 準備 [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) | 現場 demo |
| 加分 | 安全：Trivy 映像掃描 | CI 的 `docker` job（[.github/workflows/ci.yml](.github/workflows/ci.yml)） | [bonus_trivy.png](docs/evidence/bonus_trivy.png)、[trivy-report.txt](docs/evidence/trivy-report.txt) |
| 加分 | 狀態持久化（中斷後續跑） | 每步原子存檔＋`resume()`（[app/agent.py](app/agent.py)）、[scripts/resume.py](scripts/resume.py)；CI 測試 `test_state_saved_and_resume_after_interrupt`（[tests/test_agent.py](tests/test_agent.py)） | [bonus_resume.png](docs/evidence/bonus_resume.png)（系統重開後讀回存檔，仍在等待確認）、[bonus_resume_web.png](docs/evidence/bonus_resume_web.png)（重開後按同意，任務接著完成） |

## 專案結構

```
app/
  agent.py        自建 Agent Loop（權限、步數上限、存檔、稽核）
  llm.py          呼叫 Gemini；測試用假模型 ScriptedLLM
  mcp_client.py   MCP client，連到自建 MCP server
  local_tools.py  查服務狀態、重啟服務（模擬）
  policy.py       讀取 policy.yaml 權限規則
  server.py       網頁 API；static/index.html 是聊天頁面
mcp_server/
  rag_server.py   自建 MCP server（工具：search_runbook）
  rag.py          切塊、向量化、Chroma 向量庫、搜尋
data/runbooks/    10 份 IT 手冊（RAG 資料來源）
data/services.json 模擬的服務狀態
eval/             10 題評估集與評估腳本
skills/           自我改進用的 Skill 規則
tests/            自動測試（CI 會跑，不需要 API 金鑰）
docs/             評估、治理、AI 使用說明、Demo 腳本、證據截圖
```

## 常用指令

| 要做什麼 | 指令 |
|---|---|
| 啟動 | `docker compose up --build` |
| 停止 | 在終端機按 `Ctrl + C`，再執行 `docker compose down` |
| 跑評估（改進前） | `docker compose run --rm agent python -m eval.run_eval --tag before --skill off` |
| 跑評估（改進後） | `docker compose run --rm agent python -m eval.run_eval --tag after --skill on` |
| 列出對話存檔 | `docker compose run --rm agent python scripts/resume.py --list` |
| 從存檔續跑 | `docker compose run --rm agent python scripts/resume.py <對話編號>` |
| 重建手冊索引 | `docker compose run --rm agent python scripts/build_index.py --force` |
| 跑自動測試 | `docker compose run --rm -e EMBED_BACKEND=fake agent pytest -v` |

## 其他文件

- [AGENTS.md](AGENTS.md)：給 coding agent 的專案說明
- [docs/EVAL.md](docs/EVAL.md)：評估結果與自我改進前後數字
- [docs/GOVERNANCE.md](docs/GOVERNANCE.md)：一頁治理說明
- [docs/AI_USAGE.md](docs/AI_USAGE.md)：AI 使用說明
- [CONTRIBUTIONS.md](CONTRIBUTIONS.md)：組員分工
