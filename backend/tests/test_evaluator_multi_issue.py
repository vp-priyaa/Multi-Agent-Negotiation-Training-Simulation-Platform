import pytest

try:
    from backend.agents import MultiIssueAgent
    from backend.evaluator import RuleBasedEvaluator
except ModuleNotFoundError:  # Running pytest from inside backend/
    from agents import MultiIssueAgent
    from evaluator import RuleBasedEvaluator


ISSUES = ["Task ownership", "Deadlines"]


def test_price_evaluator_enforces_the_speaking_party_hard_limit():
    evaluator = RuleBasedEvaluator(buyer_max_budget=45000, seller_min_price=40000)

    buyer_result = evaluator.evaluate(
        {"speaker": "buyer", "action": "COUNTER", "offer": 46000}
    )
    seller_result = evaluator.evaluate(
        {"speaker": "seller", "action": "COUNTER", "offer": 39000}
    )

    assert buyer_result["decision"] == "REJECT"
    assert seller_result["decision"] == "REJECT"


def test_multi_issue_evaluator_requires_known_complete_terms_for_acceptance():
    evaluator = RuleBasedEvaluator(issues=ISSUES)

    invalid = evaluator.evaluate(
        {
            "speaker": "buyer",
            "action": "ACCEPT",
            "offer": {"Task ownership": "Shared"},
        }
    )
    complete = evaluator.evaluate(
        {
            "speaker": "seller",
            "action": "ACCEPT",
            "offer": {"Task ownership": "Shared", "Deadlines": "Friday"},
        }
    )

    assert invalid["decision"] == "REJECT"
    assert complete["decision"] == "ACCEPT"


def test_multi_issue_agent_accepts_only_complete_opponent_terms():
    accepted_terms = {"Task ownership": "Pair review", "Deadlines": "Friday"}
    agent = MultiIssueAgent(
        role="buyer",
        scenario={"title": "Workplace Conflict"},
        issues=ISSUES,
        llm_fn=lambda *args, **kwargs: {
            "decision": "accept",
            "offer": {},
            "message": "Agreed",
            "reasoning": "",
        },
    )
    result = agent.respond(
        [{"speaker": "seller", "offer": accepted_terms, "action": "COUNTER"}]
    )

    assert result["action"] == "ACCEPT"
    assert result["offer"] == accepted_terms


def test_multi_issue_agent_fallback_proposes_each_known_issue():
    agent = MultiIssueAgent(
        role="seller",
        scenario={"title": "Workplace Conflict"},
        issues=ISSUES,
        llm_fn=lambda *args, **kwargs: {"error": "offline"},
    )

    result = agent.respond([])

    assert result["action"] == "COUNTER"
    assert set(result["offer"]) == set(ISSUES)
    assert agent.fallback_used
    with pytest.raises(ValueError):
        MultiIssueAgent(role="seller", scenario="Test", issues=[])
