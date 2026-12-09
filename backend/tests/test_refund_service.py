import pytest

from app.services.refund_service import (
    calculate_line_refund,
    calculate_partial_refund
)


def test_partial_refund():
    assert calculate_line_refund(1000, 334) == 666


def test_full_refund_without_discount():
    assert calculate_line_refund(1000, 0) == 1000


def test_fully_discounted_line():
    assert calculate_line_refund(1000, 1000) == 0


def test_discount_cannot_exceed_subtotal():
    with pytest.raises(ValueError):
        calculate_line_refund(1000, 1200)


def test_partial_quantity_refund():
    assert calculate_partial_refund(
        quantity=2,
        unit_price_minor=20000,
        total_discount_minor=8000,
        return_quantity=1
    ) == 16000


def test_full_quantity_refund():
    assert calculate_partial_refund(
        quantity=2,
        unit_price_minor=20000,
        total_discount_minor=8000,
        return_quantity=2
    ) == 32000