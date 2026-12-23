"""RAG（檢索增強生成）的核心：切塊 → 向量化 → 存進 Chroma 向量庫 → 搜尋。"""
from __future__ import annotations

import hashlib
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config  # noqa: E402

COLLECTION = "runbooks"


# ---------- 1. 切塊 ----------
def chunk_markdown(text: str, max_chars: int = 400) -> list[str]:
    """依照段落切塊；遇到 ## 標題就開新的一塊，太長的再切開。"""
    sections = re.split(r"\n(?=## )", text.strip())
    chunks: list[str] = []
    for sec in sections:
        sec = sec.strip()
        while len(sec) > max_chars:
            cut = sec.rfind("\n", 0, max_chars)
            cut = cut if cut > max_chars // 2 else max_chars
            chunks.append(sec[:cut].strip())
            sec = sec[cut:].strip()
        if sec:
            chunks.append(sec)
    return chunks


# ---------- 2. 向量化 ----------
def fake_embed(texts: list[str], dim: int = 256) -> list[list[float]]:
    """測試用：把字切成兩個字一組做雜湊，不需要網路。相同的字越多，向量越像。"""
    out = []
    for t in texts:
        v = [0.0] * dim
        t = re.sub(r"\s+", "", t.lower())
        grams = [t[i : i + 2] for i in range(max(len(t) - 1, 1))]
        for g in grams:
            h = int(hashlib.md5(g.encode()).hexdigest(), 16)
            v[h % dim] += 1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        out.append([x / n for x in v])
    return out


def api_embed(texts: list[str]) -> list[list[float]]:
    from openai import OpenAI

    client = OpenAI(base_url=config.LLM_BASE_URL, api_key=config.LLM_API_KEY)
    resp = client.embeddings.create(model=config.EMBED_MODEL, input=texts)
    return [d.embedding for d in resp.data]


def embed(texts: list[str]) -> list[list[float]]:
    return fake_embed(texts) if config.EMBED_BACKEND == "fake" else api_embed(texts)


# ---------- 3. 向量庫 ----------
def _client():
    import chromadb
    from chromadb.config import Settings

    config.CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(config.CHROMA_DIR), settings=Settings(anonymized_telemetry=False))


def build_index(runbook_dir: Path | None = None) -> int:
    """把 data/runbooks 裡的所有 .md 檔建成索引，回傳塊數。"""
    runbook_dir = runbook_dir or config.RUNBOOK_DIR
    client = _client()
    try:
        client.delete_collection(COLLECTION)
    except Exception:
        pass
    col = client.create_collection(COLLECTION, metadata={"hnsw:space": "cosine"})
    ids, docs, metas = [], [], []
    for path in sorted(runbook_dir.glob("*.md")):
        for i, chunk in enumerate(chunk_markdown(path.read_text(encoding="utf-8"))):
            ids.append(f"{path.name}#{i}")
            docs.append(chunk)
            metas.append({"source": path.name, "chunk": i})
    if docs:
        col.add(ids=ids, documents=docs, metadatas=metas, embeddings=embed(docs))
    return len(docs)


def index_ready() -> bool:
    try:
        return _client().get_collection(COLLECTION).count() > 0
    except Exception:
        return False


def search(query: str, k: int = 3) -> list[dict]:
    col = _client().get_collection(COLLECTION)
    res = col.query(query_embeddings=embed([query]), n_results=k)
    hits = []
    for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        hits.append({"source": meta["source"], "chunk": meta["chunk"], "score": round(1 - dist, 3), "text": doc})
    return hits
