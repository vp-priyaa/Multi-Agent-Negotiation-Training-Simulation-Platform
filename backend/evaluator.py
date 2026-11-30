"""Validate negotiation decisions and participant price limits."""

import math
from typing import Any


class RuleBasedEvaluator:
    def __init__(self, buyer_max_budget=None, seller_min_price=None):
        for value in (buyer_max_budget, seller_min_price):
            if value is not None and self._normalize_offer(value) is None:
                raise ValueError("Price limits must be positive finite numbers")
        self.buyer_max_budget = buyer_max_budget
        self.seller_min_price = seller_min_price

    @staticmethod
    def _normalize_offer(value):
        if isinstance(value, bool):
            return None
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        return number if math.isfinite(number) and number > 0 else None

    def evaluate(self, response: dict[str, Any]) -> dict[str, Any]:
        action = str(response.get("action", "")).strip().upper()
        speaker = response.get("speaker")
        offer = self._normalize_offer(response.get("offer"))
        opponent = self._normalize_offer(response.get("opponent_offer"))

        if action == "REJECT":
            return {"decision": "REJECT", "message": "Offer rejected.", "offer": offer}
        if action not in {"ACCEPT", "COUNTER"}:
            return {"decision": "REJECT", "message": "Invalid decision.", "offer": None}

        if action == "ACCEPT":
            raw_offer = response.get("offer")
            if opponent is None or (raw_offer is not None and offer != opponent):
                return {"decision": "REJECT", "message": "No matching opponent offer to accept.", "offer": offer}
            offer = opponent

        valid = offer is not None
        if self.buyer_max_budget is not None or self.seller_min_price is not None:
            valid = valid and speaker in {"buyer", "seller"}
        if valid and speaker == "buyer" and self.buyer_max_budget is not None:
            valid = offer <= float(self.buyer_max_budget)
        if valid and speaker == "seller" and self.seller_min_price is not None:
            valid = offer >= float(self.seller_min_price)
        if valid and action == "ACCEPT":
            valid = ((self.buyer_max_budget is None or offer <= float(self.buyer_max_budget))
                     and (self.seller_min_price is None or offer >= float(self.seller_min_price)))

        if not valid:
            return {"decision": "REJECT", "message": "Offer is invalid or outside the allowed limits.", "offer": offer}
        return {"decision": action, "message": f"{action.title()} offer {offer:g}.", "offer": offer}
