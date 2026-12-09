
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.models import (
    Quote,
    RuleSetVersion,
    QuoteLine,
    PromotionTrace,
    CustomerVisit,
)

from app.services.promotion_evaluator import generate_candidates
from app.services.discount_allocator import allocate_discount
from app.services.eligibility import redeem_once_per_30_days
from app.algorithms.pricing_engine import optimize_promotions


# --------------------------------------------------
# RULE SNAPSHOT
# --------------------------------------------------

def _rule_snapshot(rule):
    """Convert promotion rules into JSON-safe dictionaries."""

    if isinstance(rule, dict):
        return {
            "id": rule.get("id"),
            "name": rule.get("name"),
            "promotion_type": rule.get("promotion_type"),
            "rule_config": rule.get("rule_config", {}),
            "priority": rule.get("priority", 0),
            "exclusivity_group": rule.get("exclusivity_group"),
            "is_active": rule.get("is_active", True),
        }

    return {
        "id": rule.id,
        "name": rule.name,
        "promotion_type": rule.promotion_type,
        "rule_config": rule.rule_config or {},
        "priority": rule.priority,
        "exclusivity_group": rule.exclusivity_group,
        "is_active": rule.is_active,
    }


# --------------------------------------------------
# CART PREPARATION
# --------------------------------------------------

def _prepare_cart(cart):
    """Assign deterministic IDs to individual cart units."""

    prepared = []

    for item_index, original_item in enumerate(cart or []):
        item = dict(original_item)

        quantity = item["quantity"]
        price = item["unit_price_minor"]

        if quantity <= 0:
            raise ValueError("Cart quantity must be positive")

        if price < 0:
            raise ValueError("Unit price cannot be negative")

        item["unit_ids"] = [
            f"{item_index}:{unit_index}"
            for unit_index in range(quantity)
        ]

        prepared.append(item)

    return prepared


def _calculate_subtotal(cart):
    return sum(
        item["unit_price_minor"] * item["quantity"]
        for item in cart
    )


# --------------------------------------------------
# CUSTOMER VISITS
# --------------------------------------------------

def _get_customer_visits(db, customer_id):
    """Retrieve visit dates for Nth-visit promotions."""

    visits = (
        db.query(CustomerVisit.visited_at)
        .filter(CustomerVisit.customer_id == customer_id)
        .all()
    )

    return [
        row[0]
        for row in visits
        if row[0] is not None
    ]


def _serialize_visits(visits):
    """Convert visit dates into JSON-safe strings."""

    return [
        visit.isoformat()
        for visit in visits
    ]


def _deserialize_visits(values):
    """Restore visit dates from historical snapshots."""

    visits = []

    for value in values or []:
        if isinstance(value, datetime):
            visits.append(value)
        else:
            visits.append(datetime.fromisoformat(value))

    return visits


# --------------------------------------------------
# PRICING ENGINE
# --------------------------------------------------

def _calculate_pricing(
    cart,
    rules,
    subtotal_minor,
    customer_visits=None,
    excluded_rules=None,
):
    """Calculate the best valid promotion combination."""

    excluded_rules = excluded_rules or set()

    candidates = generate_candidates(
        cart,
        rules,
        customer_visits=customer_visits or [],
    )

    candidates = [
        candidate
        for candidate in candidates
        if candidate.rule_id not in excluded_rules
    ]

    result = optimize_promotions(candidates)

    discount = min(
        result["total_savings_minor"],
        subtotal_minor,
    )

    return candidates, result, discount


# --------------------------------------------------
# DISCOUNT ALLOCATION
# --------------------------------------------------

def _save_quote_lines(db, quote, cart, discount_minor):
    """Allocate the total discount across quote lines."""

    line_data = []

    for index, item in enumerate(cart):
        line_data.append({
            "line_id": index,
            "product_id": item["product_id"],
            "quantity": item["quantity"],
            "unit_price_minor": item["unit_price_minor"],
            "subtotal_minor": (
                item["quantity"] * item["unit_price_minor"]
            ),
        })

    if not line_data:
        if discount_minor != 0:
            raise ValueError(
                "Cannot allocate a discount without cart lines"
            )
        return

    allocations = allocate_discount(
        line_data,
        discount_minor,
    )

    for line in line_data:
        allocated = allocations[line["line_id"]]
        line_subtotal = line["subtotal_minor"]

        db.add(
            QuoteLine(
                quote_id=quote.id,
                product_id=line["product_id"],
                quantity=line["quantity"],
                unit_price_minor=line["unit_price_minor"],
                discount_minor=allocated,
                final_total_minor=line_subtotal - allocated,
            )
        )


# --------------------------------------------------
# PROMOTION TRACES
# --------------------------------------------------

def _build_traces(quote_id, rules, candidates, result):
    """Save applied and rejected promotion explanations."""

    applied_ids = set(result["applied_rule_ids"])

    candidate_savings = {}

    for candidate in candidates:
        candidate_savings[candidate.rule_id] = (
            candidate_savings.get(candidate.rule_id, 0)
            + candidate.savings_minor
        )

    traces = []

    for rule in rules:
        rule_id = rule["id"]
        applied = rule_id in applied_ids

        if applied:
            reason = "Selected by the pricing optimizer"

        elif candidate_savings.get(rule_id, 0) == 0:
            reason = "Promotion was not eligible for this cart"

        else:
            reason = (
                "Not selected because it conflicted "
                "with a better promotion"
            )

        traces.append(
            PromotionTrace(
                quote_id=quote_id,
                promotion_rule_id=rule_id,
                status="applied" if applied else "rejected",
                reason=reason,
                savings_minor=(
                    candidate_savings.get(rule_id, 0)
                    if applied else 0
                ),
                details={
                    "promotion_type": rule["promotion_type"],
                    "priority": rule["priority"],
                    "exclusivity_group": rule["exclusivity_group"],
                },
            )
        )

    return traces


# --------------------------------------------------
# CREATE QUOTE
# --------------------------------------------------

def create_quote(
    db: Session,
    customer_id: str,
    subtotal_minor: int,
    discount_minor: int = 0,
    rule_snapshot=None,
    cart_snapshot=None,
    promotion_rules=None,
):
    """
    Create a quote using the active rule-set version.

    Quote, quote lines, traces and redemption records
    are committed together in one transaction.
    """

    if subtotal_minor < 0:
        raise ValueError("Subtotal cannot be negative")

    if discount_minor < 0 or discount_minor > subtotal_minor:
        raise ValueError("Invalid discount amount")

    try:
        active_version = (
            db.query(RuleSetVersion)
            .filter(RuleSetVersion.is_active.is_(True))
            .one_or_none()
        )

        if active_version is None:
            raise ValueError("No active rule-set version found")

        rules = (
            [_rule_snapshot(rule) for rule in promotion_rules]
            if promotion_rules is not None
            else (rule_snapshot or [])
        )

        cart = _prepare_cart(cart_snapshot or [])

        calculated_subtotal = _calculate_subtotal(cart)

        if cart and calculated_subtotal != subtotal_minor:
            raise ValueError(
                "Cart subtotal does not match the supplied subtotal"
            )

        # Backward compatibility for quotes without cart details.
        if not cart:
            quote = Quote(
                customer_id=customer_id,
                rule_set_version_id=active_version.id,
                rule_snapshot=rules,
                cart_snapshot=[],
                subtotal_minor=subtotal_minor,
                discount_minor=discount_minor,
                total_minor=subtotal_minor - discount_minor,
            )

            db.add(quote)
            db.flush()
            db.commit()
            db.refresh(quote)

            return quote

        # Get customer visit history for Nth-visit rules.
        customer_visits = _get_customer_visits(
            db,
            customer_id,
        )

        # Preserve visit history for historical replay.
        visit_snapshot = _serialize_visits(customer_visits)

        for item in cart:
            item["_customer_visits_snapshot"] = visit_snapshot

        excluded_rules = set()

        # Recalculate if a 30-day redemption is unavailable.
        while True:

            candidates, result, final_discount = _calculate_pricing(
                cart,
                rules,
                subtotal_minor,
                customer_visits=customer_visits,
                excluded_rules=excluded_rules,
            )

            selected_rule_ids = set(result["applied_rule_ids"])

            quote = Quote(
                customer_id=customer_id,
                rule_set_version_id=active_version.id,
                rule_snapshot=rules,
                cart_snapshot=cart,
                subtotal_minor=subtotal_minor,
                discount_minor=final_discount,
                total_minor=subtotal_minor - final_discount,
            )

            db.add(quote)
            db.flush()

            unavailable_rules = set()

            # Reserve only selected 30-day-limited promotions.
            for rule in rules:

                rule_id = rule["id"]

                if rule_id not in selected_rule_ids:
                    continue

                config = rule["rule_config"] or {}

                if not config.get("once_per_30_days", False):
                    continue

                reserved = redeem_once_per_30_days(
                    db=db,
                    customer_id=customer_id,
                    promotion_rule_id=rule_id,
                    quote_id=quote.id,
                    commit_transaction=False,
                )

                if not reserved:
                    unavailable_rules.add(rule_id)

            if not unavailable_rules:
                break

            # Remove the failed attempt and its reservations.
            db.rollback()

            excluded_rules.update(unavailable_rules)

            active_version = (
                db.query(RuleSetVersion)
                .filter(RuleSetVersion.is_active.is_(True))
                .one_or_none()
            )

            if active_version is None:
                raise ValueError("No active rule-set version found")

        # Save line-level discount allocations.
        _save_quote_lines(
            db,
            quote,
            cart,
            final_discount,
        )

        # Save promotion decision traces.
        db.add_all(
            _build_traces(
                quote.id,
                rules,
                candidates,
                result,
            )
        )

        db.commit()
        db.refresh(quote)

        return quote

    except Exception:
        db.rollback()
        raise


# --------------------------------------------------
# REPLAY ONE HISTORICAL QUOTE
# --------------------------------------------------

def replay_quote(db: Session, quote_id: int):
    """Replay a historical quote using its original snapshots."""

    quote = (
        db.query(Quote)
        .filter(Quote.id == quote_id)
        .one_or_none()
    )

    if quote is None:
        raise ValueError(f"Quote not found: {quote_id}")

    version = (
        db.query(RuleSetVersion)
        .filter(
            RuleSetVersion.id == quote.rule_set_version_id
        )
        .one_or_none()
    )

    if version is None:
        raise ValueError(
            f"Original rule-set version not found for quote {quote_id}"
        )

    original_cart = quote.cart_snapshot or []
    rules = quote.rule_snapshot or []

    if not original_cart:
        return {
            "quote_id": quote.id,
            "customer_id": quote.customer_id,
            "rule_set_version": version.version,
            "rule_snapshot": rules,
            "cart_snapshot": [],
            "subtotal_minor": quote.subtotal_minor,
            "discount_minor": quote.discount_minor,
            "total_minor": quote.total_minor,
            "replay_supported": False,
            "matches_original": True,
            "message": "Original cart snapshot is unavailable.",
        }

    visit_snapshot = (
        original_cart[0].get("_customer_visits_snapshot", [])
    )

    customer_visits = _deserialize_visits(visit_snapshot)

    cart = _prepare_cart(original_cart)

    subtotal = _calculate_subtotal(cart)

    candidates, result, discount = _calculate_pricing(
        cart,
        rules,
        subtotal,
        customer_visits=customer_visits,
    )

    replayed_total = subtotal - discount

    return {
        "quote_id": quote.id,
        "customer_id": quote.customer_id,
        "rule_set_version": version.version,
        "rule_snapshot": rules,
        "cart_snapshot": original_cart,
        "subtotal_minor": subtotal,
        "discount_minor": discount,
        "total_minor": replayed_total,
        "applied_rule_ids": result["applied_rule_ids"],
        "replay_supported": True,
        "matches_original": (
            subtotal == quote.subtotal_minor
            and discount == quote.discount_minor
            and replayed_total == quote.total_minor
        ),
    }


# --------------------------------------------------
# BULK HISTORICAL REPLAY
# --------------------------------------------------

def replay_quotes_bulk(db: Session, quote_ids: list[int]):
    """Replay multiple historical quotes efficiently."""

    if not quote_ids:
        return []

    quotes = (
        db.query(Quote)
        .filter(Quote.id.in_(quote_ids))
        .all()
    )

    quotes_by_id = {
        quote.id: quote
        for quote in quotes
    }

    missing_ids = set(quote_ids) - set(quotes_by_id)

    if missing_ids:
        raise ValueError(
            f"Quotes not found: {sorted(missing_ids)}"
        )

    version_ids = {
        quote.rule_set_version_id
        for quote in quotes
    }

    versions = (
        db.query(RuleSetVersion)
        .filter(RuleSetVersion.id.in_(version_ids))
        .all()
    )

    versions_by_id = {
        version.id: version
        for version in versions
    }

    results = []

    for quote_id in quote_ids:

        quote = quotes_by_id[quote_id]

        version = versions_by_id.get(
            quote.rule_set_version_id
        )

        if version is None:
            raise ValueError(
                f"Original rule-set version not found "
                f"for quote {quote.id}"
            )

        original_cart = quote.cart_snapshot or []
        rules = quote.rule_snapshot or []

        if not original_cart:
            results.append({
                "quote_id": quote.id,
                "customer_id": quote.customer_id,
                "rule_set_version": version.version,
                "rule_snapshot": rules,
                "cart_snapshot": [],
                "subtotal_minor": quote.subtotal_minor,
                "discount_minor": quote.discount_minor,
                "total_minor": quote.total_minor,
                "replay_supported": False,
                "matches_original": True,
                "message": "Original cart snapshot is unavailable.",
            })

            continue

        visit_snapshot = (
            original_cart[0].get("_customer_visits_snapshot", [])
        )

        customer_visits = _deserialize_visits(visit_snapshot)

        cart = _prepare_cart(original_cart)

        subtotal = _calculate_subtotal(cart)

        candidates, result, discount = _calculate_pricing(
            cart,
            rules,
            subtotal,
            customer_visits=customer_visits,
        )

        replayed_total = subtotal - discount

        results.append({
            "quote_id": quote.id,
            "customer_id": quote.customer_id,
            "rule_set_version": version.version,
            "rule_snapshot": rules,
            "cart_snapshot": original_cart,
            "subtotal_minor": subtotal,
            "discount_minor": discount,
            "total_minor": replayed_total,
            "applied_rule_ids": result["applied_rule_ids"],
            "replay_supported": True,
            "matches_original": (
                subtotal == quote.subtotal_minor
                and discount == quote.discount_minor
                and replayed_total == quote.total_minor
            ),
        })

    return results
