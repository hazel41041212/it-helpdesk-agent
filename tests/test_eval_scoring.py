from eval.run_eval import load_questions, score, summarize


def test_ten_questions():
    assert len(load_questions()) == 10


def test_score_keyword_and_citation():
    q = {"keywords": [["30"]], "source": "password.md"}
    assert score(q, "等 30 分鐘。來源：password.md", []) == {"correct": True, "cited": True}
    assert score(q, "等一下", []) == {"correct": False, "cited": False}


def test_tool_requirement():
    q = {"keywords": [["down"]], "source": "vpn.md", "tool": "get_service_status"}
    assert score(q, "vpn 是 down", [])["correct"] is False
    assert score(q, "vpn 是 down", ["get_service_status"])["correct"] is True


def test_summarize():
    rows = [{"correct": True, "cited": True}, {"correct": False, "cited": None}]
    s = summarize(rows)
    assert s["accuracy"] == 0.5 and s["citation_rate"] == 1.0
