
import random
import time
import statistics
import math

from app.algorithms.pricing_engine import (
    PromotionCandidate,
    optimize_promotions
)


def test_500_rule_performance():

    random.seed(42)

    candidates = []

    # Generate 500 promotion rules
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

    print("\n========== 500 RULE PERFORMANCE TEST ==========")

    # Warm-up runs (not included in measurements)
    for _ in range(10):
        optimize_promotions(candidates)

    execution_times = []
    expected_savings = None

    # Measure 100 runs
    for run in range(100):

        start = time.perf_counter()

        result = optimize_promotions(candidates)

        elapsed = (time.perf_counter() - start) * 1000

        execution_times.append(elapsed)

        if expected_savings is None:
            expected_savings = result["total_savings_minor"]

        assert result["total_savings_minor"] == expected_savings

        if (run + 1) % 10 == 0:
            print(
                f"Completed {run + 1}/100 runs | "
                f"Latest: {elapsed:.3f} ms"
            )

    # Nearest-rank P95
    sorted_times = sorted(execution_times)

    p95_index = math.ceil(0.95 * len(sorted_times)) - 1
    p95 = sorted_times[p95_index]

    average = statistics.mean(execution_times)
    maximum = max(execution_times)
    minimum = min(execution_times)

    print("\n--------------- RESULTS ----------------")
    print(f"Rules: 500")
    print(f"Cart units: 30")
    print(f"Measured runs: {len(execution_times)}")
    print(f"Minimum: {minimum:.3f} ms")
    print(f"Average: {average:.3f} ms")
    print(f"Maximum: {maximum:.3f} ms")
    print(f"P95: {p95:.3f} ms")
    print(f"Expected savings: {expected_savings}")
    print("----------------------------------------")

    # Required performance target
    assert p95 < 50, (
        f"P95 requirement failed: {p95:.3f} ms (target <50 ms)"
    )

    print("PERFORMANCE TARGET PASSED")
