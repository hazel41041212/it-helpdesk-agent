"""測試設定：用假的向量與暫存資料夾，不需要網路也不需要 API 金鑰。"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_runtime(tmp_path, monkeypatch):
    monkeypatch.setenv("EMBED_BACKEND", "fake")
    monkeypatch.setenv("RUNTIME_DIR", str(tmp_path))
    from app import config

    monkeypatch.setattr(config, "EMBED_BACKEND", "fake")
    monkeypatch.setattr(config, "RUNTIME_DIR", tmp_path)
    monkeypatch.setattr(config, "CHROMA_DIR", tmp_path / "chroma")
    monkeypatch.setattr(config, "STATE_DIR", tmp_path / "state")
    monkeypatch.setattr(config, "AUDIT_LOG", tmp_path / "audit.jsonl")
    monkeypatch.setattr(config, "SERVICES_FILE", tmp_path / "services.json")
    yield tmp_path
