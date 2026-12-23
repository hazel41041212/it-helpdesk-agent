"""自建 MCP server：把「查 IT 手冊」包成標準 MCP 工具。

Agent 會用 stdio（標準輸入輸出）把這支程式當成子程式啟動，再透過 MCP 協定呼叫工具。
單獨測試：python mcp_server/rag_server.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp.server.fastmcp import FastMCP  # noqa: E402

from mcp_server import rag  # noqa: E402

mcp = FastMCP("it-runbook-rag")


@mcp.tool()
def search_runbook(query: str, k: int = 3) -> str:
    """搜尋公司內部 IT 維運手冊（runbook）。回傳最相關的段落與來源檔名，回答時請引用來源。"""
    if not rag.index_ready():
        rag.build_index()
    hits = rag.search(query, k=k)
    if not hits:
        return "手冊中找不到相關內容。"
    lines = []
    for h in hits:
        lines.append(f"[來源：{h['source']}｜相似度 {h['score']}]\n{h['text']}")
    return "\n\n---\n\n".join(lines)


if __name__ == "__main__":
    mcp.run()  # 預設用 stdio
