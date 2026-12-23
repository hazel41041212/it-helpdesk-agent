"""工具權限：每個工具是 allow（直接做）、ask（先問人）或 deny（禁止）。

規則寫在 policy.yaml。沒寫到的工具一律當成 deny，這樣最安全。
"""
from __future__ import annotations

import yaml

from app import config

VALID = {"allow", "ask", "deny"}


def load_policy(path=None) -> dict[str, str]:
    path = path or config.POLICY_FILE
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    rules = data.get("tools", {})
    return {name: (level if level in VALID else "deny") for name, level in rules.items()}


def decide(policy: dict[str, str], tool_name: str) -> str:
    return policy.get(tool_name, "deny")
