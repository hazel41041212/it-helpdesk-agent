"""所有設定都從環境變數（.env）讀取，程式裡不寫死任何密碼。"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ---- 模型設定（預設用 Google Gemini 免費 API 的 OpenAI 相容端點）----
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")
LLM_API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-2.5-flash")
EMBED_MODEL = os.getenv("EMBED_MODEL", "gemini-embedding-001")

# "api" = 呼叫真的 embedding API；"fake" = 測試用的假向量（CI 不用網路）
EMBED_BACKEND = os.getenv("EMBED_BACKEND", "api")

# ---- Harness 設定 ----
MAX_STEPS = int(os.getenv("MAX_STEPS", "8"))          # 一次任務最多想幾步
USE_SKILL = os.getenv("USE_SKILL", "false").lower() == "true"  # 自我改進開關

# ---- 檔案位置 ----
DATA_DIR = ROOT / "data"
RUNBOOK_DIR = DATA_DIR / "runbooks"
RUNTIME_DIR = Path(os.getenv("RUNTIME_DIR", str(ROOT / "runtime")))   # 會變動的資料都放這
CHROMA_DIR = RUNTIME_DIR / "chroma"
STATE_DIR = RUNTIME_DIR / "state"
AUDIT_LOG = RUNTIME_DIR / "audit.jsonl"
SERVICES_FILE = RUNTIME_DIR / "services.json"
POLICY_FILE = ROOT / "policy.yaml"
SKILL_FILE = ROOT / "skills" / "helpdesk_skill.md"
