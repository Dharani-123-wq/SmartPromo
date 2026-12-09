from sqlalchemy.orm import Session

from app.models import (
    Quote,
    RuleSetVersion,
    PromotionTrace,
    QuoteLine
)

from app.services.promotion_evaluator import generate_candidates
from app.algorithms.pricing_engine import optimize_promotions
from app.services.discount_allocator import allocate_discount
from app.services.eligibility import redeem_once_per_30_days
def replay_quotes_bulk(db: Session, quote_ids: list[int]):
    """
    Replay multiple historical quotes efficiently.

    Uses:
    1. One query to fetch all quotes.
    2. One query to fetch all referenced rule versions.
    3. In-memory pricing calculations.
    """

    if not quote_ids:
        return []

    # Fetch all requested quotes in one query
    quotes = (
        db.query(Quote)
        .filter(Quote.id.in_(quote_ids))
        .all()
    )

    quotes_by_id = {quote.id: quote for quote in quotes}

    missing_ids = set(quote_ids) - set(quotes_by_id)

    if missing_ids:
        raise ValueError(
            f"Quotes not found: {sorted(missing_ids)}"
        )

    # Fetch all required historical versions in one query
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

    # Replay each quote using its original snapshots
    for quote_id in quote_ids:

        quote = quotes_by_id[quote_id]

        version = versions_by_id.get(
            quote.rule_set_version_id
        )

        if version is None:
            raise ValueError(
                f"Original rule set version not found "
                f"for quote {quote.id}"
            )

        cart = quote.cart_snapshot or []
        rules = quote.rule_snapshot or []

        if not cart:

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
                "message": "Original cart snapshot is unavailable."
            })

            continue

        candidates = generate_candidates(cart, rules)

        result = optimize_promotions(candidates)

        subtotal = sum(
            item["unit_price_minor"] * item["quantity"]
            for item in cart
        )

        discount = min(
            result["total_savings_minor"],
            subtotal
        )

        replayed_total = subtotal - discount

        results.append({
            "quote_id": quote.id,
            "customer_id": quote.customer_id,
            "rule_set_version": version.version,
            "subtotal_minor": subtotal,
            "discount_minor": discount,
            "total_minor": replayed_total,
            "applied_rule_ids": result["applied_rule_ids"],
            "replay_supported": True,
            "matches_original": (
                subtotal == quote.subtotal_minor
                and discount == quote.discount_minor
                and replayed_total == quote.total_minor
            )
        })

    return results