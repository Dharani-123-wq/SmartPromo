
import random

from app.algorithms.pricing_engine import (
    PromotionCandidate,
    optimize_promotions
)


def test_1000_deterministic_runs():

    random.seed(42)

    candidates = []

    # Generate a fixed set of 500 promotion candidates
    for i in range(500):

        unit = random.randint(1, 30)

        candidates.append(
            PromotionCandidate(
                rule_id=i + 1,
                savings_minor=random.randint(100, 2000),
                units=frozenset({unit}),
                priority=random.randint(1, 10),
                exclusivity_group=(
                    f"group_{random.randint(1, 20)}"
                    if i % 3 == 0 else None
                )
            )
        )

    # Calculate the expected result
    expected = optimize_promotions(candidates)

    # Repeat optimization 1000 times
    for run in range(1000):

        actual = optimize_promotions(candidates)

        assert actual["total_savings_minor"] == (
            expected["total_savings_minor"]
        ), f"Savings mismatch at run {run + 1}"

        assert actual["applied_rule_ids"] == (
            expected["applied_rule_ids"]
        ), f"Rule selection mismatch at run {run + 1}"

    print("\n1000 deterministic executions PASSED")
    print("Expected savings:", expected["total_savings_minor"])
    print("Applied rules:", len(expected["applied_rule_ids"]))
