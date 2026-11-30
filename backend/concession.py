"""Bounded price concessions used by the negotiation agents."""

import math


def suggest_counter(role, current, opponent, limit, rate, minimum_step=0.0):
    """Move toward the opponent without crossing the participant's hard limit."""
    if role not in {"buyer", "seller"}:
        raise ValueError("role must be buyer or seller")
    values = (current, opponent, limit, rate, minimum_step)
    if any(isinstance(v, bool) or not isinstance(v, (int, float))
           or not math.isfinite(v) for v in values):
        raise ValueError("concession values must be finite numbers")
    if min(current, opponent, limit) <= 0 or not 0 < rate <= 1 or minimum_step < 0:
        raise ValueError("invalid concession limits or rate")
    if (role == "buyer" and current > limit) or (role == "seller" and current < limit):
        raise ValueError("current offer violates the participant's limit")

    if role == "buyer":
        gap = min(limit, opponent) - current
        return min(limit, current + max(gap * rate, minimum_step))
    gap = current - max(limit, opponent)
    return max(limit, current - max(gap * rate, minimum_step))
