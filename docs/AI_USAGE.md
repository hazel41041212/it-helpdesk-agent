# AI 使用說明

> 本專案大量使用生成式 AI 協助開發，以下照實說明。

## 使用了哪些 AI 工具

| 工具 | 用在哪裡 |
|---|---|
| Claude（claude.ai） | 構思架構與簡化範圍、產生專案初版程式碼、測試與文件草稿、協助解讀錯誤訊息與除錯 |
| Google Gemini API（`gemini-3.1-flash-lite`、`gemini-embedding-001`） | 專案執行時 agent 本身使用的 LLM 與 embedding 模型 |

## AI 產生的部分

- 專案初版程式碼（`app/`、`mcp_server/`、`eval/`、`tests/`）
- Dockerfile、compose.yaml、GitHub Actions 設定
- 10 份模擬的 IT 手冊與 10 題評估題目
- 文件草稿（README、GOVERNANCE、EVAL 等），其中評估數字與失敗案例都來自實際執行結果

## 我們自己做的部分

- 選擇企業情境（IT 服務台）與功能範圍
- 在自己的電腦安裝 Docker、設定 API 金鑰、啟動系統
- 實際操作 demo 流程並截圖（查手冊附來源、危險動作人工確認、稽核紀錄）
- 執行評估，閱讀每題的實際回答，找出失敗案例，並確認 Skill 規則有對應到真實的失敗
- 上傳 GitHub、確認 CI 綠燈、整理證據
- 填寫並檢查所有文件，準備 demo 與 Q&A

## 開發過程中遇到並解決的問題

這些問題是在實際執行時發現的，經由 AI 協助判斷原因後修正：

| 問題 | 原因 | 解決方式 |
|---|---|---|
| `docker compose up` 找不到設定檔 | 解壓縮後多一層資料夾，終端機位置錯誤 | 切換到正確的資料夾再執行 |
| 呼叫模型出現 404 | 原本設定的模型名稱已不提供 | 查詢可用模型清單，改用 `gemini-3.1-flash-lite` |
| 使用工具後出現 400 | Gemini 3 回傳的 thought signature 沒有原封不動傳回 | 修改 `app/llm.py`，保留模型回傳的完整工具呼叫資料 |
| 偶發 503 / 429 | Google 伺服器忙碌、免費額度用完 | 加入自動等待重試；評估改為每題存檔、可續跑 |
| 第 10 題評估結果異常 | demo 時重啟了 VPN，評估讀到被改過的狀態 | 每次評估前重置模擬服務狀態，兩次評估重跑以確保公平 |
| CI 失敗 | Trivy action 的版本標籤名稱已改變 | 改用 `aquasecurity/trivy-action@v0.36.0` |

## 如何確認 AI 產生的內容是對的

- 自動測試（`pytest`，共 18 項）在 GitHub Actions 上通過
- 實際逐一操作 demo 流程，確認每個功能都能用
- 評估數字由程式實際執行產生，沒有手動修改；並逐題檢查回答內容，發現評分程式的限制也照實寫進 [EVAL.md](EVAL.md)
