"""本地工具：查服務狀態、重啟服務。

這是「模擬」的服務，資料存在 runtime/services.json，不會真的動到任何電腦。
"""
from __future__ import annotations

import json
import shutil

from app import config


def _load() -> dict:
    if not config.SERVICES_FILE.exists():
        config.SERVICES_FILE.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(config.DATA_DIR / "services.json", config.SERVICES_FILE)
    return json.loads(config.SERVICES_FILE.read_text(encoding="utf-8"))


def _save(data: dict) -> None:
    config.SERVICES_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def get_service_status(service: str) -> str:
    data = _load()
    if service not in data:
        return f"找不到服務 '{service}'。可用的服務有：{', '.join(data)}"
    s = data[service]
    return f"服務 {service}：狀態={s['status']}；說明={s['note']}"


def restart_service(service: str) -> str:
    data = _load()
    if service not in data:
        return f"找不到服務 '{service}'，沒有重啟任何東西。"
    data[service]["status"] = "running"
    data[service]["note"] = "已由 IT 小幫手重啟，目前正常"
    _save(data)
    return f"已重啟 {service}，現在狀態為 running。"


# 給模型看的工具說明（OpenAI tools 格式）
LOCAL_TOOL_SPECS = [
    {
        "type": "function",
        "function": {
            "name": "get_service_status",
            "description": "查詢公司內部某個 IT 服務目前的狀態。服務名稱例如 vpn、email、printer、wifi、erp。",
            "parameters": {
                "type": "object",
                "properties": {"service": {"type": "string", "description": "服務名稱，例如 vpn"}},
                "required": ["service"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "restart_service",
            "description": "重啟某個 IT 服務。這是危險動作，系統會先請使用者確認。",
            "parameters": {
                "type": "object",
                "properties": {"service": {"type": "string", "description": "服務名稱，例如 vpn"}},
                "required": ["service"],
            },
        },
    },
]

LOCAL_TOOLS = {"get_service_status": get_service_status, "restart_service": restart_service}
