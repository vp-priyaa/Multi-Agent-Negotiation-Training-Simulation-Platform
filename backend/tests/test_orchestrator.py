import pytest
from orchestrator import NegotiationOrchestrator


class MockAgent:
    def __init__(self, response):
        self.response = response

    def respond(self, history):
        return self.response.copy()


class MockEvaluator:
    def evaluate(self, response):
        return {
            "decision": response["action"],
            "message": "Mock evaluation",
            "offer": response.get("offer")
        }


def test_agreement():
    buyer = MockAgent({
        "message": "I accept",
        "offer": 40000,
        "action": "ACCEPT"
    })

    seller = MockAgent({
        "message": "Counteroffer",
        "offer": 45000,
        "action": "COUNTER"
    })

    evaluator = MockEvaluator()

    orchestrator = NegotiationOrchestrator(
        buyer, seller, evaluator, max_rounds=5
    )

    result = orchestrator.run_negotiation()

    assert result["status"] == "AGREEMENT_REACHED"
    assert result["final_offer"] == 40000


def test_max_rounds():
    buyer = MockAgent({
        "message": "Counteroffer",
        "offer": 30000,
        "action": "COUNTER"
    })

    seller = MockAgent({
        "message": "Counteroffer",
        "offer": 35000,
        "action": "COUNTER"
    })

    evaluator = MockEvaluator()

    orchestrator = NegotiationOrchestrator(
        buyer, seller, evaluator, max_rounds=2
    )

    result = orchestrator.run_negotiation()

    assert result["status"] == "MAX_ROUNDS_REACHED"
    assert result["current_round"] == 2
