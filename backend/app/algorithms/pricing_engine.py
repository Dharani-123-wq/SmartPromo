
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class PromotionCandidate:
    rule_id: int
    savings_minor: int
    units: frozenset[int]
    priority: int = 0
    exclusivity_group: Optional[str] = None


def _selection_key(selection):
    return tuple(sorted(
        (-c.priority, c.rule_id) for c in selection
    ))


def _exact_optimizer(candidates):
    """Exact branch-and-bound for multi-unit candidates."""

    candidates = sorted(
        candidates,
        key=lambda c: (-c.savings_minor, -c.priority, c.rule_id)
    )

    n = len(candidates)
    suffix = [0] * (n + 1)

    for i in range(n - 1, -1, -1):
        suffix[i] = suffix[i + 1] + candidates[i].savings_minor

    best_savings = 0
    best_selection = []
    selected = []

    def search(i, used_units, used_groups, savings):
        nonlocal best_savings, best_selection

        if i == n:
            if (
                savings > best_savings
                or (
                    savings == best_savings
                    and _selection_key(selected)
                    < _selection_key(best_selection)
                )
            ):
                best_savings = savings
                best_selection = selected.copy()
            return

        if savings + suffix[i] < best_savings:
            return

        candidate = candidates[i]

        units_conflict = bool(candidate.units & used_units)

        group_conflict = (
            candidate.exclusivity_group is not None
            and candidate.exclusivity_group in used_groups
        )

        if not units_conflict and not group_conflict:
            selected.append(candidate)

            groups = used_groups

            if candidate.exclusivity_group is not None:
                groups = groups | {candidate.exclusivity_group}

            search(
                i + 1,
                used_units | candidate.units,
                groups,
                savings + candidate.savings_minor
            )

            selected.pop()

        search(i + 1, used_units, used_groups, savings)

    search(0, frozenset(), frozenset(), 0)

    return best_savings, best_selection


def _hungarian_max(weights):
    """Maximum-weight rectangular assignment."""

    n = len(weights)
    m = len(weights[0])

    u = [0] * (n + 1)
    v = [0] * (m + 1)
    p = [0] * (m + 1)
    way = [0] * (m + 1)

    for i in range(1, n + 1):
        p[0] = i
        j0 = 0

        minv = [float("inf")] * (m + 1)
        used = [False] * (m + 1)

        while True:
            used[j0] = True
            i0 = p[j0]

            delta = float("inf")
            j1 = 0

            for j in range(1, m + 1):
                if not used[j]:
                    cost = -weights[i0 - 1][j - 1]
                    cur = cost - u[i0] - v[j]

                    if cur < minv[j]:
                        minv[j] = cur
                        way[j] = j0

                    if minv[j] < delta:
                        delta = minv[j]
                        j1 = j

            for j in range(m + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta

            j0 = j1

            if p[j0] == 0:
                break

        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1

            if j0 == 0:
                break

    assignment = [-1] * n

    for j in range(1, m + 1):
        if p[j] != 0:
            assignment[p[j] - 1] = j - 1

    return assignment


def _single_unit_optimizer(candidates):
    """
    Exact maximum-savings assignment for single-unit promotions.

    Optimization:
    - Keep only the best ungrouped candidate per unit.
    - Keep one assignment column per exclusivity group.
    - Use one private fallback column per unit.
    """

    units = sorted({
        next(iter(c.units)) for c in candidates
    })

    groups = sorted({
        c.exclusivity_group
        for c in candidates
        if c.exclusivity_group is not None
    })

    unit_index = {
        unit: index
        for index, unit in enumerate(units)
    }

    group_index = {
        group: index
        for index, group in enumerate(groups)
    }

    max_rule_id = max(
        (c.rule_id for c in candidates),
        default=0
    )

    max_priority = max(
        (abs(c.priority) for c in candidates),
        default=0
    )

    # Ensure savings always dominate tie-breaking scores.
    max_tie_score = (
        (2 * max_priority + 2) * (max_rule_id + 1)
        + max_rule_id
        + 1
    )

    scale = len(units) * max_tie_score + 1

    group_count = len(groups)
    unit_count = len(units)

    # Group columns + one private fallback column per unit.
    column_count = group_count + unit_count

    weights = [
        [0] * column_count
        for _ in units
    ]

    chosen = {}

    def calculate_weight(candidate):
        tie_score = (
            (candidate.priority + max_priority + 1)
            * (max_rule_id + 1)
            + (max_rule_id - candidate.rule_id)
        )

        return candidate.savings_minor * scale + tie_score

    for candidate in candidates:

        row = unit_index[next(iter(candidate.units))]
        weight = calculate_weight(candidate)

        if candidate.exclusivity_group is None:

            # All ungrouped promotions compete for this unit's
            # single private fallback column.
            col = group_count + row

        else:

            # All candidates in the same group share one column.
            col = group_index[candidate.exclusivity_group]

        key = (row, col)

        if weight > weights[row][col]:
            weights[row][col] = weight
            chosen[key] = candidate

    assignment = _hungarian_max(weights)

    selection = []

    for row, col in enumerate(assignment):
        candidate = chosen.get((row, col))

        if candidate is not None:
            selection.append(candidate)

    return (
        sum(c.savings_minor for c in selection),
        selection
    )


def optimize_promotions(candidates):
    """Maximize savings while respecting unit and group conflicts."""

    candidates = [
        c for c in candidates
        if c.savings_minor > 0 and c.units
    ]

    if not candidates:
        return {
            "total_savings_minor": 0,
            "applied_rule_ids": []
        }

    if all(len(c.units) == 1 for c in candidates):
        total, selection = _single_unit_optimizer(candidates)

    else:
        total, selection = _exact_optimizer(candidates)

    selection.sort(
        key=lambda c: (-c.priority, c.rule_id)
    )

    return {
        "total_savings_minor": total,
        "applied_rule_ids": [
            c.rule_id for c in selection
        ]
    }
