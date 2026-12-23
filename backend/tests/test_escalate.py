from app.agents.escalate import check_escalation_keywords


def test_legal_threat_matches() -> None:
    reason = check_escalation_keywords("I will sue you if this is not resolved.")
    assert reason is not None
    assert "legal_threat" in reason

    reason_case = check_escalation_keywords("We are taking LEGAL ACTION.")
    assert reason_case is not None
    assert "legal_threat" in reason_case


def test_safety_issue_matches() -> None:
    reason = check_escalation_keywords("The charger sparked and caused a fire hazard.")
    assert reason is not None
    assert "safety_issue" in reason


def test_fraud_or_security_matches() -> None:
    reason = check_escalation_keywords("My account was hacked with unauthorized charges.")
    assert reason is not None
    assert "fraud_or_security" in reason


def test_whole_word_does_not_match_substring() -> None:
    assert check_escalation_keywords("there is an issue with my order") is None


def test_normal_messages_do_not_match() -> None:
    assert check_escalation_keywords("Where is my package? It is late.") is None
    assert check_escalation_keywords("How do I reset my password?") is None
    assert check_escalation_keywords("") is None
