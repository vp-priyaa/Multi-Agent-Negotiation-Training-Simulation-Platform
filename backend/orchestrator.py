from typing import Any


class NegotiationOrchestrator:
    """
    Coordinates buyer and seller agents during negotiation.

    Expected agent interface:
        agent.respond(history) -> dict

    Expected evaluator interface:
        evaluator.evaluate(response) -> dict

    Agent response:
        {
            "message": "I can offer 40000",
            "offer": 40000,
            "action": "COUNTER"
        }

    Evaluator response:
        {
            "decision": "COUNTER",
            "message": "Offer is within negotiation limits",
            "offer": 40000
        }
    """

    VALID_ACTIONS = {"ACCEPT", "COUNTER", "REJECT"}

    def __init__(
        self,
        buyer: Any,
        seller: Any,
        evaluator: Any,
        max_rounds: int = 10
    ):
        if max_rounds < 1:
            raise ValueError("max_rounds must be at least 1")

        self.buyer = buyer
        self.seller = seller
        self.evaluator = evaluator
        self.max_rounds = max_rounds

        self.history = []
        self.current_round = 0
        self.current_speaker = "buyer"
        self.status = "NOT_STARTED"
        self.final_offer = None
        self.termination_reason = None

    def update_history(self, speaker, response):
        """Store each negotiation message and decision."""

        self.history.append({
            "round": self.current_round,
            "speaker": speaker,
            "message": response.get("message", ""),
            "offer": response.get("offer"),
            "action": response.get("action")
        })

    def execute_turn(self, agent, speaker):
        """Execute one agent turn and validate its response."""

        response = agent.respond(self.history)

        if not isinstance(response, dict):
            raise TypeError("Agent response must be a dictionary")

        action = str(response.get("action", "")).upper()

        if action not in self.VALID_ACTIONS:
            raise ValueError(f"Invalid agent action: {action}")

        response["action"] = action
        self.update_history(speaker, response)

        return response

    def evaluate_response(self, response):
        """Ask Member 4's evaluator to evaluate the response."""

        result = self.evaluator.evaluate(response)

        if not isinstance(result, dict):
            raise TypeError("Evaluator result must be a dictionary")

        decision = str(result.get("decision", "")).upper()

        if decision not in self.VALID_ACTIONS:
            raise ValueError(f"Invalid evaluator decision: {decision}")

        result["decision"] = decision
        return result

    def check_termination(self, result):
        """Check whether negotiation should stop."""

        decision = result["decision"]

        if decision == "ACCEPT":
            self.status = "AGREEMENT_REACHED"
            self.termination_reason = "Offer accepted"
            self.final_offer = result.get("offer")
            return True

        if decision == "REJECT":
            self.status = "NEGOTIATION_FAILED"
            self.termination_reason = "Offer rejected"
            return True

        return False

    def run_negotiation(self):
        """Run buyer and seller turns until termination."""

        if self.status != "NOT_STARTED":
            raise RuntimeError("This negotiation has already been started")

        self.status = "IN_PROGRESS"

        while self.current_round < self.max_rounds:

            self.current_round += 1

            # Buyer turn
            buyer_response = self.execute_turn(
                self.buyer, "buyer"
            )

            buyer_result = self.evaluate_response(buyer_response)

            if self.check_termination(buyer_result):
                break

            # Seller turn
            seller_response = self.execute_turn(
                self.seller, "seller"
            )

            seller_result = self.evaluate_response(seller_response)

            if self.check_termination(seller_result):
                break

        else:
            self.status = "MAX_ROUNDS_REACHED"
            self.termination_reason = "Maximum negotiation rounds reached"

        return self.get_result()

    def get_result(self):
        """Return the complete negotiation result."""

        return {
            "status": self.status,
            "current_round": self.current_round,
            "max_rounds": self.max_rounds,
            "current_speaker": self.current_speaker,
            "history": self.history,
            "final_offer": self.final_offer,
            "termination_reason": self.termination_reason
        }
