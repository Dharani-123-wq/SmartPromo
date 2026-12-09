from app.algorithms.pricing_engine import (
    PromotionCandidate,
    optimize_promotions
)

from test_golden_carts import GOLDEN_CASES


def test_1000_deterministic_runs():

    expected_results = []

    # Run all 40 golden cases once and store expected results
    for case_name, candidates, expected_savings, expected_ids in GOLDEN_CASES:

        result = optimize_promotions(candidates)

        expected_results.append((
            result["total_savings_minor"],
            sorted(result["applied_rule_ids"])
        ))

    # Repeat all 40 cases 1000 times
    for run in range(1000):

        for index, (
            case_name,
            candidates,
            expected_savings,
            expected_ids
        ) in enumerate(GOLDEN_CASES):

            result = optimize_promotions(candidates)

            actual = (
                result["total_savings_minor"],
                sorted(result["applied_rule_ids"])
            )

            assert actual == expected_results[index], (
                f"Non-deterministic result in run {run + 1}, "
                f"case {case_name}"
            )