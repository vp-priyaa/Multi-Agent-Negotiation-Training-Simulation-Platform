import importlib
import logging
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from backend.concession import suggest_counter
from backend.evaluator import RuleBasedEvaluator
from backend.orchestrator import NegotiationOrchestrator


@pytest.mark.parametrize(
    "role,current,opponent,limit,expected",
    [("buyer", 40, 100, 50, 50), ("seller", 100, 20, 80, 80)],
)
def test_concessions_respect_limits(role, current, opponent, limit, expected):
    assert suggest_counter(role, current, opponent, limit, 1, 100) == expected


@pytest.mark.parametrize(
    "args",
    [
        ("other", 40, 100, 50, 0.5),
        ("buyer", 51, 100, 50, 0.5),
        ("seller", 79, 20, 80, 0.5),
        ("buyer", 40, float("nan"), 50, 0.5),
        ("buyer", 40, 100, 50, 0),
        ("buyer", True, 100, 50, 0.5),
    ],
)
def test_invalid_concession_inputs(args):
    with pytest.raises(ValueError):
        suggest_counter(*args)


@pytest.mark.parametrize(
    "payload,decision",
    [
        ({"action": "COUNTER", "speaker": "buyer", "offer": 101}, "REJECT"),
        ({"action": "COUNTER", "speaker": "seller", "offer": 49}, "REJECT"),
        ({"action": "COUNTER", "speaker": "seller", "offer": 50}, "COUNTER"),
        ({"action": "COUNTER", "speaker": "buyer", "offer": float("inf")}, "REJECT"),
        ({"action": "COUNTER", "speaker": "buyer", "offer": True}, "REJECT"),
        ({"action": "UNKNOWN", "speaker": "buyer", "offer": 70}, "REJECT"),
        ({"action": "ACCEPT", "speaker": "buyer", "offer": 70}, "REJECT"),
        ({"action": "ACCEPT", "speaker": "buyer", "offer": 70, "opponent_offer": 80}, "REJECT"),
        ({"action": "ACCEPT", "speaker": "buyer", "opponent_offer": 80}, "ACCEPT"),
        ({"action": "ACCEPT", "speaker": "buyer", "opponent_offer": 101}, "REJECT"),
        ({"action": "ACCEPT", "speaker": "seller", "opponent_offer": 49}, "REJECT"),
        ({"action": "REJECT", "speaker": "seller", "offer": 10}, "REJECT"),
    ],
)
def test_decisions_and_price_limits(payload, decision):
    result = RuleBasedEvaluator(100, 50).evaluate(payload)
    assert result["decision"] == decision
    if decision == "ACCEPT":
        assert result["offer"] == 80


class ScriptedAgent:
    def __init__(self, *responses):
        self.responses = iter(responses)

    def respond(self, history):
        return next(self.responses)


def test_agreement_records_counter_and_completed_round():
    buyer = ScriptedAgent({"action": "COUNTER", "offer": 70})
    seller = ScriptedAgent({"action": "ACCEPT"})
    result = NegotiationOrchestrator(buyer, seller, RuleBasedEvaluator(100, 50)).run_negotiation()
    assert result["status"] == "AGREEMENT_REACHED"
    assert result["final_offer"] == result["last_offer"] == 70
    assert result["rounds_completed"] == 1
    assert [turn["turn"] for turn in result["history"]] == [1, 2]


def test_invalid_counter_does_not_replace_last_offer():
    buyer = ScriptedAgent({"action": "COUNTER", "offer": 70})
    seller = ScriptedAgent({"action": "COUNTER", "offer": 30})
    result = NegotiationOrchestrator(buyer, seller, RuleBasedEvaluator(100, 50)).run_negotiation()
    assert result["status"] == "NEGOTIATION_FAILED"
    assert result["last_offer"] == 70
    assert result["final_offer"] is None
    assert result["rounds_completed"] == 1


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setenv("MONGODB_URI", "mongodb://localhost:27017")
    main = importlib.import_module("backend.main")
    agents = importlib.import_module("backend.agents")
    monkeypatch.setattr(agents, "get_agent_reply_safe", lambda *args, **kwargs: {})
    for collection in ("negotiations_collection", "history_collection", "evaluations_collection"):
        monkeypatch.setattr(main, collection, MagicMock())
    return main, TestClient(main.app)


def test_api_breakdown_without_price_overlap_and_persists_order(api):
    main, client = api
    response = client.post("/api/negotiation/run", json={
        "target_price": 40, "max_budget": 45, "asking_price": 100,
        "min_price": 80, "max_rounds": 10,
    })
    assert response.status_code == 200
    result = response.json()
    assert result["status"] in {"NEGOTIATION_FAILED", "MAX_ROUNDS_REACHED"}
    assert result["final_offer"] is None
    assert result["warnings"]
    documents = main.history_collection.insert_many.call_args.args[0]
    assert [turn["turn"] for turn in documents] == list(range(1, len(documents) + 1))
    assert main.evaluations_collection.insert_many.called


def test_api_accepts_counterparty_offer_and_persists_agreement(api, monkeypatch):
    main, client = api
    replies = iter([
        {"decision": "counter", "offer": {"price": 70}, "message": "I offer 70"},
        {"decision": "accept", "offer": {"price": 70}, "message": "Agreed"},
    ])
    agents = importlib.import_module("backend.agents")
    monkeypatch.setattr(agents, "get_agent_reply_safe", lambda *args, **kwargs: next(replies))
    response = client.post("/api/negotiation/run", json={
        "target_price": 70, "max_budget": 100, "asking_price": 100, "min_price": 50,
    })
    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "AGREEMENT_REACHED"
    assert result["final_offer"] == 70
    assert "warnings" not in result
    assert main.negotiations_collection.insert_one.call_args.args[0]["final_offer"] == 70


def test_agent_does_not_accept_a_different_amount():
    agents = importlib.import_module("backend.agents")
    seller = agents.SellerAgent(
        scenario="price", asking_price=100, min_price=50,
        llm_fn=lambda *args, **kwargs: {"decision": "accept", "offer": 80, "message": "Deal"},
    )
    response = seller.respond([{"speaker": "buyer", "offer": 70, "action": "COUNTER"}])
    assert seller.fallback_used
    assert response["action"] != "ACCEPT" or response["offer"] == 70


def test_api_validation_and_database_errors(api):
    main, client = api
    assert client.post("/api/negotiation/run", json={"target_price": 100, "max_budget": 50}).status_code == 400
    main.negotiations_collection.insert_one.side_effect = RuntimeError("database down")
    response = client.post("/api/negotiation/run", json={})
    assert response.status_code == 500
    assert "failed" in response.json()["detail"].lower()


def test_cors_allows_local_frontend(api):
    _, client = api
    response = client.options("/api/negotiation/run", headers={
        "Origin": "http://127.0.0.1:5173",
        "Access-Control-Request-Method": "POST",
    })
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"


def test_request_and_turn_diagnostics(api, caplog):
    _, client = api
    caplog.set_level(logging.INFO, logger="uvicorn.error")
    response = client.options("/api/negotiation/run", headers={
        "Origin": "http://localhost:5173",
        "Access-Control-Request-Method": "POST",
    })
    assert response.status_code == 200
    response = client.post("/api/negotiation/run", json={"scenario": "private scenario", "max_rounds": 1})
    assert response.status_code == 200
    assert "method=OPTIONS" in caplog.text
    assert "status=200 cors_origin='http://localhost:5173'" in caplog.text
    assert "method=POST" in caplog.text
    assert "Negotiation turn starting" in caplog.text
    assert "Agent fallback" in caplog.text
    assert "MongoDB writes complete" in caplog.text
    assert "private scenario" not in caplog.text


def test_gemini_attempt_logs_without_error_details(monkeypatch, caplog):
    service = importlib.import_module("backend.llm_service")
    client = MagicMock()
    client.models.generate_content.side_effect = RuntimeError("secret diagnostic text")
    monkeypatch.setattr(service, "_get_client", lambda: client)
    monkeypatch.setattr(service.config, "MAX_RETRIES", 1)
    monkeypatch.setattr(service.config, "GEMINI_MODEL", "test-model")
    monkeypatch.setattr(service.config, "GEMINI_FALLBACK_MODEL", "test-model")
    caplog.set_level(logging.INFO, logger="uvicorn.error")
    with pytest.raises(service.LLMError):
        service.call_gemini("private prompt")
    assert "Gemini attempt starting model=test-model" in caplog.text
    assert "error_type=RuntimeError" in caplog.text
    assert "private prompt" not in caplog.text
    assert "secret diagnostic text" not in caplog.text
