import pytest

try:
    from backend.concession import ConcessionStrategy
except ModuleNotFoundError:  # Running pytest from inside backend/
    from concession import ConcessionStrategy


def test_buyer_and_seller_concessions_move_within_hard_limits():
    buyer = ConcessionStrategy("buyer", minimum=40000, maximum=50000, target=40000, concession_rate=0.5)
    seller = ConcessionStrategy("seller", minimum=40000, maximum=60000, target=60000, concession_rate=0.5)

    buyer_offer = buyer.suggest(opponent_offer=60000, current_offer=42000)
    seller_offer = seller.suggest(opponent_offer=40000, current_offer=58000)

    assert 42000 < buyer_offer <= 50000
    assert 40000 <= seller_offer < 58000


def test_concession_rejects_invalid_input_and_reports_no_progress():
    strategy = ConcessionStrategy("buyer", minimum=40000, maximum=50000, target=40000)

    assert strategy.suggest(opponent_offer=39000, current_offer=40000) is None
    with pytest.raises(ValueError):
        strategy.suggest(opponent_offer=float("nan"))


def test_concession_configuration_is_validated():
    with pytest.raises(ValueError):
        ConcessionStrategy("buyer", minimum=0, maximum=50000, target=40000)
    with pytest.raises(ValueError):
        ConcessionStrategy("mediator", minimum=40000, maximum=50000, target=45000)
