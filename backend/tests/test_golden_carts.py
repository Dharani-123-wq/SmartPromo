import pytest

from app.algorithms.pricing_engine import (
    PromotionCandidate,
    optimize_promotions
)


def candidate(rule_id, savings, units, priority=0, group=None):
    return PromotionCandidate(
        rule_id=rule_id,
        savings_minor=savings,
        units=frozenset(units),
        priority=priority,
        exclusivity_group=group
    )


GOLDEN_CASES = [

    # 1-8: Basic promotion cases

    ("empty_cart", [], 0, []),

    ("single_promotion",
     [candidate(1, 100, [1])], 100, [1]),

    ("two_non_overlapping",
     [candidate(1, 100, [1]),
      candidate(2, 200, [2])], 300, [1, 2]),

    ("overlapping_promotions",
     [candidate(1, 100, [1]),
      candidate(2, 200, [1])], 200, [2]),

    ("best_of_three",
     [candidate(1, 100, [1]),
      candidate(2, 300, [1]),
      candidate(3, 200, [1])], 300, [2]),

    ("all_disjoint",
     [candidate(1, 100, [1]),
      candidate(2, 200, [2]),
      candidate(3, 300, [3])], 600, [1, 2, 3]),

    ("zero_savings",
     [candidate(1, 0, [1])], 0, []),

    ("negative_savings",
     [candidate(1, -100, [1])], 0, []),


    # 9-16: Exclusivity cases

    ("same_exclusivity_group",
     [candidate(1, 100, [1], group="A"),
      candidate(2, 200, [2], group="A")], 200, [2]),

    ("different_exclusivity_groups",
     [candidate(1, 100, [1], group="A"),
      candidate(2, 200, [2], group="B")], 300, [1, 2]),

    ("same_group_and_overlap",
     [candidate(1, 100, [1], group="A"),
      candidate(2, 300, [1], group="A")], 300, [2]),

    ("three_same_group",
     [candidate(1, 100, [1], group="A"),
      candidate(2, 200, [2], group="A"),
      candidate(3, 400, [3], group="A")], 400, [3]),

    ("group_none_can_stack",
     [candidate(1, 100, [1]),
      candidate(2, 200, [2], group="A"),
      candidate(3, 300, [3], group="A")], 400, [1, 3]),

    ("two_groups",
     [candidate(1, 100, [1], group="A"),
      candidate(2, 200, [2], group="B"),
      candidate(3, 300, [3], group="A"),
      candidate(4, 400, [4], group="B")], 700, [3, 4]),

    ("group_and_non_group",
     [candidate(1, 100, [1], group="A"),
      candidate(2, 200, [2]),
      candidate(3, 300, [3], group="A")], 500, [2, 3]),

    ("independent_groups",
     [candidate(1, 100, [1], group="A"),
      candidate(2, 200, [2], group="B"),
      candidate(3, 300, [3], group="C")], 600, [1, 2, 3]),


    # 17-24: Priority and tie-breaking cases

    ("equal_savings_lower_rule_id",
     [candidate(2, 100, [1]),
      candidate(1, 100, [1])], 100, [1]),

    ("equal_savings_higher_priority",
     [candidate(1, 100, [1], priority=1),
      candidate(2, 100, [1], priority=5)], 100, [2]),

    ("savings_beats_priority",
     [candidate(1, 200, [1], priority=1),
      candidate(2, 100, [1], priority=10)], 200, [1]),

    ("priority_with_disjoint_units",
     [candidate(1, 100, [1], priority=1),
      candidate(2, 200, [2], priority=10)], 300, [1, 2]),

    ("equal_total_combination",
     [candidate(1, 300, [1]),
      candidate(2, 100, [2]),
      candidate(3, 200, [1, 2])], 400, [1, 2]),

    ("equal_total_priority_tiebreak",
     [candidate(1, 300, [1], priority=1),
      candidate(2, 100, [2], priority=10),
      candidate(3, 200, [1, 2], priority=5)], 400, [1, 2]),

    ("multiple_equal_options",
     [candidate(1, 100, [1]),
      candidate(2, 100, [1]),
      candidate(3, 100, [1])], 100, [1]),

    ("priority_same_group",
     [candidate(1, 100, [1], priority=1, group="A"),
      candidate(2, 100, [2], priority=5, group="A")], 100, [2]),


    # 25-32: Multi-unit cases

    ("multi_unit_promotion",
     [candidate(1, 300, [1, 2])], 300, [1]),

    ("partial_overlap",
     [candidate(1, 300, [1, 2]),
      candidate(2, 200, [2, 3])], 300, [1]),

    ("non_overlapping_multi_unit",
     [candidate(1, 300, [1, 2]),
      candidate(2, 400, [3, 4])], 700, [1, 2]),

    ("one_unit_vs_multi_unit",
     [candidate(1, 200, [1]),
      candidate(2, 500, [1, 2])], 500, [2]),

    ("three_unit_conflict",
     [candidate(1, 100, [1, 2]),
      candidate(2, 200, [2, 3]),
      candidate(3, 300, [3, 4])], 400, [1, 3]),

    ("independent_multi_unit",
     [candidate(1, 200, [1, 2]),
      candidate(2, 300, [3, 4]),
      candidate(3, 400, [5, 6])], 900, [1, 2, 3]),

    ("large_savings_wins",
     [candidate(1, 100, [1]),
      candidate(2, 1000, [1, 2]),
      candidate(3, 200, [2])], 1000, [2]),

    ("combined_savings_win",
     [candidate(1, 200, [1]),
      candidate(2, 300, [2]),
      candidate(3, 400, [1, 2])], 500, [1, 2]),


    # 33-40: Adversarial cases

    ("adversarial_overlap_chain",
     [candidate(1, 100, [1, 2]),
      candidate(2, 200, [2, 3]),
      candidate(3, 300, [3, 4])], 400, [1, 3]),

    ("adversarial_exclusivity_conflict",
     [candidate(1, 500, [1], group="A"),
      candidate(2, 400, [2], group="A"),
      candidate(3, 300, [3], group="B")], 800, [1, 3]),

    ("adversarial_greedy_trap",
     [candidate(1, 500, [1, 2]),
      candidate(2, 300, [1]),
      candidate(3, 300, [2])], 600, [2, 3]),

    ("adversarial_zero_and_negative",
     [candidate(1, 0, [1]),
      candidate(2, -50, [2]),
      candidate(3, 100, [3])], 100, [3]),

    ("adversarial_equal_total",
     [candidate(1, 400, [1, 2]),
      candidate(2, 200, [1]),
      candidate(3, 200, [2])], 400, [1]),

    ("adversarial_group_and_overlap",
     [candidate(1, 200, [1], group="A"),
      candidate(2, 300, [1, 2], group="B"),
      candidate(3, 250, [3], group="A"),
      candidate(4, 200, [4], group="C")], 750, [2, 3, 4]),

    ("adversarial_multiple_conflicts",
     [candidate(1, 100, [1], group="A"),
      candidate(2, 200, [2], group="A"),
      candidate(3, 300, [2, 3], group="B"),
      candidate(4, 400, [4], group="B")], 600, [2, 4]),

    ("adversarial_many_choices",
     [candidate(1, 100, [1]),
      candidate(2, 200, [1]),
      candidate(3, 300, [2]),
      candidate(4, 400, [2]),
      candidate(5, 500, [3])], 1100, [2, 4, 5]),
]


# --------------------------------
# GOLDEN CART TESTS
# --------------------------------

@pytest.mark.parametrize(
    "case_name,candidates,expected_savings,expected_ids",
    GOLDEN_CASES,
    ids=[case[0] for case in GOLDEN_CASES]
)
def test_golden_cart(
    case_name,
    candidates,
    expected_savings,
    expected_ids
):

    result = optimize_promotions(candidates)

    assert result["total_savings_minor"] == expected_savings

    # Compare IDs without depending on output ordering
    assert sorted(result["applied_rule_ids"]) == sorted(expected_ids)


# --------------------------------
# VERIFY GOLDEN CASE COUNT
# --------------------------------

def test_exactly_40_golden_cases():
    assert len(GOLDEN_CASES) == 40