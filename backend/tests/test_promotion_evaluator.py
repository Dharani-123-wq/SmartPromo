
from types import SimpleNamespace

from app.services.promotion_evaluator import generate_candidates
from app.algorithms.pricing_engine import optimize_promotions


# TEST 1: Percentage Discount
def test_percentage_discount():

    cart = [
        {
            "product_id": 1,
            "category": "Shirts",
            "unit_price_minor": 2000,
            "quantity": 1,
            "unit_ids": [101]
        }
    ]

    rules = [
        SimpleNamespace(
            id=1,
            is_active=True,
            promotion_type="percentage",
            rule_config={
                "target_type": "category",
                "target_value": "Shirts",
                "discount_type": "percentage",
                "value": 20
            },
            priority=1,
            exclusivity_group=None
        )
    ]

    candidates = generate_candidates(cart, rules)
    result = optimize_promotions(candidates)

    assert result["total_savings_minor"] == 400


# TEST 2: Fixed Discount
def test_fixed_discount():

    cart = [
        {
            "product_id": 1,
            "category": "Shirts",
            "unit_price_minor": 2000,
            "quantity": 1,
            "unit_ids": [101]
        }
    ]

    rules = [
        SimpleNamespace(
            id=2,
            is_active=True,
            promotion_type="fixed",
            rule_config={
                "target_type": "product",
                "target_value": 1,
                "discount_type": "fixed",
                "value": 500
            },
            priority=1,
            exclusivity_group=None
        )
    ]

    candidates = generate_candidates(cart, rules)
    result = optimize_promotions(candidates)

    assert result["total_savings_minor"] == 500


# TEST 3: Buy 2 Get 1 Free
def test_buy_two_get_one_free():

    cart = [
        {
            "product_id": 1,
            "category": "Shirts",
            "unit_price_minor": 2000,
            "quantity": 3,
            "unit_ids": [101, 102, 103]
        }
    ]

    rules = [
        SimpleNamespace(
            id=3,
            is_active=True,
            promotion_type="buy_x_get_y",
            rule_config={
                "buy_quantity": 2,
                "free_quantity": 1,
                "category": "Shirts"
            },
            priority=1,
            exclusivity_group=None
        )
    ]

    candidates = generate_candidates(cart, rules)
    result = optimize_promotions(candidates)

    assert result["total_savings_minor"] == 2000
    assert result["applied_rule_ids"] == [3]
def test_bundle_pricing():

    cart = [
        {
            "product_id": 1,
            "category": "Electronics",
            "unit_price_minor": 3000,
            "quantity": 1,
            "unit_ids": [101]
        },
        {
            "product_id": 2,
            "category": "Electronics",
            "unit_price_minor": 2000,
            "quantity": 1,
            "unit_ids": [102]
        }
    ]

    rules = [
        SimpleNamespace(
            id=4,
            is_active=True,
            promotion_type="bundle",
            rule_config={
                "products": {"1": 1, "2": 1},
                "bundle_price_minor": 4000
            },
            priority=1,
            exclusivity_group=None
        )
    ]

    candidates = generate_candidates(cart, rules)
    result = optimize_promotions(candidates)

    assert result["total_savings_minor"] == 1000
def test_order_threshold():

    cart = [
        {
            "product_id": 1,
            "category": "Shirts",
            "unit_price_minor": 3000,
            "quantity": 1,
            "unit_ids": [101]
        }
    ]

    rules = [
        SimpleNamespace(
            id=5,
            is_active=True,
            promotion_type="order_threshold",
            rule_config={
                "minimum_spend_minor": 2000,
                "discount_minor": 500
            },
            priority=1,
            exclusivity_group=None
        )
    ]

    candidates = generate_candidates(cart, rules)
    result = optimize_promotions(candidates)

    assert result["total_savings_minor"] == 500
