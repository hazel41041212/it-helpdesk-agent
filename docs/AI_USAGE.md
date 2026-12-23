# AI 使用說明

> 請依照實際情況修改。老實寫清楚，比假裝全部自己寫更好。

## 使用了哪些 AI 工具

| 工具 | 用在哪裡 |
|---|---|
| Claude（claude.ai） | 構思架構、產生專案初版程式碼、測試與文件草稿 |
| （如果有用）GitHub Copilot | 修改程式、解釋錯誤訊息 |
| Google Gemini API | 專案執行時的模型（agent 本身用的 LLM 與 embedding） |

## AI 產生的部分

- 專案初版程式碼（`app/`、`mcp_server/`、`eval/`、`tests/`）
- Dockerfile、compose.yaml、GitHub Actions 設定
- 10 份假的 IT 手冊與 10 題評估題目
- 文件草稿（README、GOVERNANCE 等）

## 我自己做的部分

- 選擇企業情境與功能範圍
- 在自己電腦上安裝、啟動、除錯，確認系統可以運作
- 執行評估，**實際找出失敗案例**，並依照結果調整 Skill 規則
- 填寫 EVAL.md 的真實數字、截圖證據
- 檢查並修改所有文件內容，準備與進行 demo
- （其他：請補充）

## 如何確認 AI 產生的內容是對的

- 自動測試（`pytest`，共 18 項）在 GitHub Actions 上通過
- 自己逐一操作 demo 流程，確認每個功能都能用
- 評估數字由程式實際執行產生，沒有手動修改
