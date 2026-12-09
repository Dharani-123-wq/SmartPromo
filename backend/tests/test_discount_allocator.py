import pytest

from app.services.discount_allocator import allocate_discount


def test_equal_discount_allocation():

    lines = [
        {"line_id": 1, "subtotal_minor": 1000},
        {"line_id": 2, "subtotal_minor": 1000},
        {"line_id": 3, "subtotal_minor": 1000}
    ]

    result = allocate_discount(lines, 1000)

    assert result == {
        1: 333,
        2: 333,
        3: 334
    }


def test_discount_allocation_sums_exactly():

    lines = [
        {"line_id": 1, "subtotal_minor": 2000},
        {"line_id": 2, "subtotal_minor": 3000},
        {"line_id": 3, "subtotal_minor": 5000}
    ]

    result = allocate_discount(lines, 1500)

    assert sum(result.values()) == 1500


def test_discount_cannot_exceed_subtotal():

    lines = [
        {"line_id": 1, "subtotal_minor": 1000}
    ]

    with pytest.raises(ValueError):
        allocate_discount(lines, 1500)