import pytest
from fastapi import HTTPException
from pydantic import ValidationError

try:
    from backend.main import AgentSetup, NegotiationRequest, run_negotiation
except ModuleNotFoundError:  # Running pytest from inside backend/
    from main import AgentSetup, NegotiationRequest, run_negotiation


@pytest.mark.parametrize("title", ["Salary Negotiation", "Vendor Agreement"])
def test_price_scenarios_return_bounded_negotiation_transcripts(title):
    request = NegotiationRequest(
        scenario={"title": title, "context": f"Practice {title.lower()}."},
        negotiation_type="price",
        buyer=AgentSetup(name="Buyer", target_price=40000, max_budget=45000),
        seller=AgentSetup(name="Seller", asking_price=45000, min_price=42000),
        max_rounds=5,
    )

    result = run_negotiation(request)

    assert result["history"]
    assert result["status"] == "AGREEMENT_REACHED"
    assert 42000 <= result["final_offer"] <= 45000
    for turn in result["history"]:
        if turn["action"] != "COUNTER":
            continue
        if turn["speaker"] == "buyer":
            assert 0 < turn["offer"] <= 45000
        else:
            assert turn["offer"] >= 42000


def test_workplace_scenario_runs_as_multi_issue_negotiation():
    issues = ["Task ownership", "Deadlines", "Workload", "Communication"]
    request = NegotiationRequest(
        scenario={
            "title": "Workplace Conflict",
            "context": "Two colleagues agree on responsibilities and deadlines.",
            "issues": issues,
        },
        negotiation_type="multi_issue",
        buyer=AgentSetup(name="Colleague A", goal="Clarify responsibilities"),
        seller=AgentSetup(name="Colleague B", goal="Set realistic deadlines"),
        max_rounds=3,
    )

    result = run_negotiation(request)

    assert result["status"] == "AGREEMENT_REACHED"
    assert set(result["final_offer"]) == set(issues)
    assert all(set(turn["offer"]) == set(issues) for turn in result["history"])
    assert result["warnings"]


def test_api_rejects_missing_price_limits_and_invalid_round_count():
    with pytest.raises(HTTPException) as error:
        run_negotiation(
            NegotiationRequest(
                scenario="Salary Negotiation",
                buyer=AgentSetup(),
                seller=AgentSetup(asking_price=45000, min_price=40000),
            )
        )
    assert error.value.status_code == 422
    with pytest.raises(ValidationError):
        NegotiationRequest(
            scenario="Salary Negotiation",
            buyer=AgentSetup(target_price=40000, max_budget=45000),
            seller=AgentSetup(asking_price=45000, min_price=40000),
            max_rounds=0,
        )
