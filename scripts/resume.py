"""加分項「狀態持久化」示範：從存檔續跑一個中斷的對話。

用法：docker compose run --rm agent python scripts/resume.py <session_id>
列出所有存檔：docker compose run --rm agent python scripts/resume.py --list
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config  # noqa: E402

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] == "--list":
        for p in sorted(config.STATE_DIR.glob("*.json")):
            s = json.loads(p.read_text(encoding="utf-8"))
            print(f"{s['session_id']}\t狀態={s['status']}\t步數={s['steps']}")
        sys.exit(0)
    from app.agent import Agent
    from app.llm import RealLLM

    res = Agent(llm=RealLLM()).resume(sys.argv[1])
    print(json.dumps(res, ensure_ascii=False, indent=2))
