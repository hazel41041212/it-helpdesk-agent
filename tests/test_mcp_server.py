"""確認自建 MCP server 真的能用 MCP 協定列出並呼叫工具。"""
from app.mcp_client import call_mcp_tool, list_mcp_tools


def test_mcp_lists_search_tool():
    names = [t["function"]["name"] for t in list_mcp_tools()]
    assert "search_runbook" in names


def test_mcp_call_returns_citation():
    out = call_mcp_tool("search_runbook", {"query": "印表機 卡紙"})
    assert "來源：" in out
