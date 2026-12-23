from mcp_server import rag


def test_chunking_splits_by_heading():
    text = "# 標題\n\n## A\n內容一\n\n## B\n內容二"
    chunks = rag.chunk_markdown(text)
    assert len(chunks) == 3
    assert chunks[1].startswith("## A")


def test_build_index_and_search_returns_source():
    n = rag.build_index()
    assert n > 10
    hits = rag.search("帳號被鎖定 解鎖 密碼", k=3)
    assert hits[0]["source"] == "password.md"
