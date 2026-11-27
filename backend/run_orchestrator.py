
from orchestrator import NegotiationOrchestrator


class MockBuyer:
    def respond(self, history):
        return {
            "message": "Buyer offers 40000",
            "offer": 40000,
            "action": "COUNTER"
        }


class MockSeller:
    def respond(self, history):
        return {
            "message": "Seller accepts the offer",
            "offer": 40000,
            "action": "ACCEPT"
        }


class MockEvaluator:
    def evaluate(self, response):
        return {
            "decision": response["action"],
            "message": "Decision evaluated",
            "offer": response["offer"]
        }


buyer = MockBuyer()
seller = MockSeller()
evaluator = MockEvaluator()

orchestrator = NegotiationOrchestrator(
    buyer=buyer,
    seller=seller,
    evaluator=evaluator,
    max_rounds=5
)

result = orchestrator.run_negotiation()

print("\n===== PACTORA NEGOTIATION RESULT =====")
print("Status:", result["status"])
print("Rounds:", result["current_round"])
print("Final Offer:", result["final_offer"])
print("Reason:", result["termination_reason"])

print("\n===== NEGOTIATION HISTORY =====")

for item in result["history"]:
    print(item)
