"""MCP client：啟動自建的 MCP server，問它有哪些工具，並呼叫工具。

為了讓程式簡單好懂，每次呼叫都開一個新連線（慢一點點，但不容易出錯）。
"""
from __future__ import annotations

import asyncio
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app import config

SERVER_SCRIPT = str(config.ROOT / "mcp_server" / "rag_server.py")


KEEP_KEYS = {"type", "description", "properties", "required", "items", "enum"}


def clean_schema(schema: dict) -> dict:
    """只保留各家模型都看得懂的 JSON Schema 欄位（例如 Gemini 不接受某些欄位）。"""
    out = {k: v for k, v in schema.items() if k in KEEP_KEYS}
    if "properties" in out:
        out["properties"] = {name: clean_schema(p) for name, p in out["properties"].items()}
    if "items" in out and isinstance(out["items"], dict):
        out["items"] = clean_schema(out["items"])
    out.setdefault("type", "object")
    return out


def _params() -> StdioServerParameters:
    return StdioServerParameters(command=sys.executable, args=[SERVER_SCRIPT], env=dict(os.environ))


async def _list_tools() -> list[dict]:
    async with stdio_client(_params()) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            result = await s.list_tools()
            return [
                {
                    "type": "function",
                    "function": {
                        "name": t.name,
                        "description": t.description or "",
                        "parameters": clean_schema(t.inputSchema),
                    },
                }
                for t in result.tools
            ]


async def _call_tool(name: str, args: dict) -> str:
    async with stdio_client(_params()) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            result = await s.call_tool(name, args)
            return "\n".join(getattr(c, "text", str(c)) for c in result.content)


def list_mcp_tools() -> list[dict]:
    return asyncio.run(_list_tools())


def call_mcp_tool(name: str, args: dict) -> str:
    return asyncio.run(_call_tool(name, args))
