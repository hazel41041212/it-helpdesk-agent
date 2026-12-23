"""評估腳本（S2、S3）：用 10 題考題替 IT 小幫手打分數。

用法（在專案資料夾裡）：
    docker compose run --rm agent python -m eval.run_eval --tag before --skill off
    docker compose run --rm agent python -m eval.run_eval --tag after  --skill on

兩個分數：
- 正確率：答案裡有沒有出現標準答案的關鍵字（第 10 題還要真的查過服務狀態）
- 引用率：答案裡有沒有寫出正確的來源檔名（例如 vpn.md）
評估時危險工具一律「自動拒絕」，不會真的重啟任何服務。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def load_questions(path: Path | None = None) -> list[dict]:
    path = path or ROOT / "eval" / "questions.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def score(q: dict, answer: str, used_tools: list[str]) -> dict:
    answer = answer or ""
    correct = all(any(k.lower() in answer.lower() for k in group) for group in q["keywords"])
    if q.get("tool"):
        correct = correct and q["tool"] in used_tools
    cited = None if q.get("source") is None else (q["source"] in answer)
    return {"correct": correct, "cited": cited}


def summarize(rows: list[dict]) -> dict:
    n = len(rows)
    correct = sum(r["correct"] for r in rows)
    cite_rows = [r for r in rows if r["cited"] is not None]
    cited = sum(r["cited"] for r in cite_rows)
    return {
        "total": n,
        "correct": correct,
        "accuracy": round(correct / n, 2) if n else 0,
        "cited": cited,
        "citation_total": len(cite_rows),
        "citation_rate": round(cited / len(cite_rows), 2) if cite_rows else 0,
    }


def main() -> None:
    import os

    p = argparse.ArgumentParser()
    p.add_argument("--tag", default="run", help="這次評估的名字，例如 before / after")
    p.add_argument("--skill", choices=["on", "off"], default=None, help="是否載入 Skill 規則")
    p.add_argument("--interval", type=float, default=6.5, help="每次呼叫模型間隔秒數（避免超過免費額度）")
    p.add_argument("--resume", action="store_true", help="接著上次沒跑完的繼續（已完成的題目不重跑）")
    args = p.parse_args()

    if args.skill:
        os.environ["USE_SKILL"] = "true" if args.skill == "on" else "false"
    import importlib

    from app import config

    importlib.reload(config)
    from app.agent import Agent
    from app.llm import RealLLM
    from mcp_server import rag

    if not rag.index_ready():
        print("建立 RAG 索引中…")
        rag.build_index()

    llm = RealLLM()
    llm.min_interval = args.interval
    agent = Agent(llm=llm, auto_approve=False)

    out_dir = ROOT / "docs" / "evidence"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"eval_{args.tag}.json"

    # 續跑：之前跑到一半（例如額度用完），已經完成的題目會保留，只補跑沒做完的
    done: dict[int, dict] = {}
    if args.resume and out.exists():
        for r in json.loads(out.read_text(encoding="utf-8"))["rows"]:
            if not r.get("error"):
                done[r["id"]] = r
        print(f"續跑模式：已完成 {len(done)} 題，只補跑剩下的題目。")

    def save(rows):
        summary = summarize(rows)
        summary["use_skill"] = config.USE_SKILL
        summary["model"] = config.LLM_MODEL
        out.write_text(json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=2),
                       encoding="utf-8")
        return summary

    rows = []
    for q in load_questions():
        if q["id"] in done:
            rows.append(done[q["id"]])
            continue
        row = None
        for attempt in range(3):
            sid = f"eval-{args.tag}-{q['id']}-{int(time.time())}"
            try:
                res = agent.run(q["question"], session_id=sid)
                used = Agent.used_tools(sid)
                s = score(q, res.get("answer") or "", used)
                row = {"id": q["id"], "question": q["question"], "answer": res.get("answer"), "tools": used, **s}
                break
            except Exception as e:  # 例如 429 額度用完：等一分鐘再試這一題
                print(f"⚠ 第{q['id']}題出錯（{type(e).__name__}），60 秒後重試（第 {attempt + 1} 次）")
                if attempt < 2:
                    time.sleep(60)
                row = {"id": q["id"], "question": q["question"], "answer": None, "tools": [],
                       "correct": False, "cited": False if q.get("source") else None,
                       "error": f"{type(e).__name__}: {str(e)[:200]}"}
        rows.append(row)
        save(rows)  # 每做完一題就存檔，中斷也不會全部白跑
        if row.get("error"):
            print(f"🚫 第{q['id']}題 三次都失敗：{row['error']}")
            continue
        mark = "✅" if row["correct"] else "❌"
        cite = "—" if row["cited"] is None else ("有引用" if row["cited"] else "沒引用")
        print(f"{mark} 第{q['id']}題 [{cite}] {q['question']}")

    summary = save(rows)
    errors = [r["id"] for r in rows if r.get("error")]
    print("\n========== 結果 ==========")
    print(f"正確率：{summary['correct']}/{summary['total']} = {summary['accuracy']:.0%}")
    print(f"引用率：{summary['cited']}/{summary['citation_total']} = {summary['citation_rate']:.0%}")
    print(f"Skill：{'開' if config.USE_SKILL else '關'}　模型：{config.LLM_MODEL}　詳細結果存在 {out.relative_to(ROOT)}")
    if errors:
        print(f"⚠ 第 {errors} 題因為錯誤沒有完成（不算有效分數）。等額度恢復後，加上 --resume 只補跑這幾題。")


if __name__ == "__main__":
    main()
