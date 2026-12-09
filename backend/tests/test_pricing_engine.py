from app.algorithms.pricing_engine import (
    PromotionCandidate,
    optimize_promotions
)


# Test 1: Select the promotion with the highest savings
def test_best_price_selection():

    candidates = [
        PromotionCandidate(1, 1000, frozenset({1, 2})),
        PromotionCandidate(2, 1600, frozenset({1, 2}))
    ]

    result = optimize_promotions(candidates)

    assert result["total_savings_minor"] == 1600
    assert result["applied_rule_ids"] == [2]


# Test 2: Promotions in the same exclusivity group
# cannot be applied together
def test_exclusivity_group():

    candidates = [
        PromotionCandidate(
            1, 1000, frozenset({1}), 0, "GROUP_A"
        ),
        PromotionCandidate(
            2, 1500, frozenset({2}), 0, "GROUP_A"
        )
    ]

    result = optimize_promotions(candidates)

    assert result["total_savings_minor"] == 1500
    assert result["applied_rule_ids"] == [2]


# Test 3: Choose the best combination instead of
# selecting one individually attractive promotion
def test_best_combination_not_greedy():

    candidates = [
        PromotionCandidate(
            1, 1000, frozenset({1, 2})
        ),
        PromotionCandidate(
            2, 600, frozenset({1})
        ),
        PromotionCandidate(
            3, 600, frozenset({2})
        )
    ]

    result = optimize_promotions(candidates)

    assert result["total_savings_minor"] == 1200
    assert result["applied_rule_ids"] == [2, 3]