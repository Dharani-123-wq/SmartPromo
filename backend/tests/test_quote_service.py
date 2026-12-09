
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.services.quote_service import create_quote, replay_quote


# TEST 1: Create quote using active rule version
def test_create_quote_uses_active_version():

    db = MagicMock()

    version = SimpleNamespace(id=1, version=12)

    db.query.return_value.filter.return_value.one_or_none.return_value = version

    db.add = MagicMock()
    db.commit = MagicMock()
    db.refresh = lambda quote: None

    quote = create_quote(
        db,
        customer_id="CUST001",
        subtotal_minor=5000,
        discount_minor=500
    )

    assert quote.rule_set_version_id == 1
    assert quote.total_minor == 4500
    assert quote.rule_snapshot == []
    assert quote.cart_snapshot == []


# TEST 2: Replay quote using original rule version
def test_replay_uses_original_version():

    db = MagicMock()

    quote = SimpleNamespace(
        id=10,
        customer_id="CUST001",
        rule_set_version_id=1,
        subtotal_minor=5000,
        discount_minor=500,
        total_minor=4500,
        rule_snapshot=[],
        cart_snapshot=[]
    )

    version = SimpleNamespace(id=1, version=12)

    db.query.return_value.filter.return_value.one_or_none.side_effect = [
        quote,
        version
    ]

    result = replay_quote(db, 10)

    assert result["quote_id"] == 10
    assert result["customer_id"] == "CUST001"
    assert result["rule_set_version"] == 12
    assert result["subtotal_minor"] == 5000
    assert result["discount_minor"] == 500
    assert result["total_minor"] == 4500
    assert result["rule_snapshot"] == []
    assert result["replay_supported"] is False
    assert result["matches_original"] is True


# TEST 3: Handle missing quote
def test_replay_missing_quote():

    db = MagicMock()

    db.query.return_value.filter.return_value.one_or_none.return_value = None

    with pytest.raises(ValueError, match="Quote not found"):
        replay_quote(db, 999)


# TEST 4: Reject invalid discount
def test_create_quote_rejects_invalid_discount():

    db = MagicMock()

    with pytest.raises(ValueError, match="Invalid discount amount"):
        create_quote(
            db,
            customer_id="CUST001",
            subtotal_minor=5000,
            discount_minor=6000
        )


# TEST 5: Reject negative subtotal
def test_create_quote_rejects_negative_subtotal():

    db = MagicMock()

    with pytest.raises(ValueError, match="Subtotal cannot be negative"):
        create_quote(
            db,
            customer_id="CUST001",
            subtotal_minor=-100,
            discount_minor=0
        )
