"""建立 RAG 索引：把 data/runbooks 的手冊切塊、向量化、存進 Chroma。
容器啟動時會自動執行；手冊有修改時可以手動再跑一次：
    docker compose run --rm agent python scripts/build_index.py --force
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp_server import rag  # noqa: E402

if __name__ == "__main__":
    if "--force" in sys.argv or not rag.index_ready():
        n = rag.build_index()
        print(f"索引建立完成，共 {n} 個段落。")
    else:
        print("索引已存在，略過。（要重建請加 --force）")
