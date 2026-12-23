from app.policy import decide, load_policy


def test_policy_file_levels():
    p = load_policy()
    assert decide(p, "search_runbook") == "allow"
    assert decide(p, "restart_service") == "ask"


def test_unknown_tool_is_denied():
    assert decide(load_policy(), "delete_everything") == "deny"
