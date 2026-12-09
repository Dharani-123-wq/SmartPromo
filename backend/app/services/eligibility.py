from datetime import datetime, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session


def check_nth_visit(customer_visits, required_visit):
    """Check eligibility for an Nth-visit promotion within a month."""

    if required_visit <= 0:
        return False

    now = datetime.now(timezone.utc)

    monthly_visits = [
        visit for visit in customer_visits
        if visit.year == now.year and visit.month == now.month
    ]

    return len(monthly_visits) == required_visit - 1


def check_once_per_30_days(redemption_dates):
    """Check whether a customer can redeem within 30 days."""

    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=30)

    for redemption in redemption_dates:
        if redemption.tzinfo is None:
            redemption = redemption.replace(tzinfo=timezone.utc)

        if redemption >= cutoff:
            return False

    return True


def redeem_once_per_30_days(
    db: Session,
    customer_id: str,
    promotion_rule_id: int,
    quote_id: int = None,
    commit_transaction: bool = True
):
    """
    Atomically enforce one redemption per customer and rule
    within 30 days using a PostgreSQL advisory transaction lock.

    Set commit_transaction=False when called inside a larger
    transaction, such as quote creation.
    """

    if db.bind.dialect.name != "postgresql":
        raise RuntimeError(
            "Concurrency-safe redemption requires PostgreSQL"
        )

    try:
        lock_key = f"{customer_id}:{promotion_rule_id}"

        db.execute(
            text(
                "SELECT pg_advisory_xact_lock("
                "hashtextextended(:lock_key, 0))"
            ),
            {"lock_key": lock_key}
        )

        cutoff = datetime.now(timezone.utc) - timedelta(days=30)

        existing = db.execute(
            text("""
                SELECT id
                FROM redemptions
                WHERE customer_id = :customer_id
                  AND promotion_rule_id = :rule_id
                  AND redeemed_at >= :cutoff
                LIMIT 1
            """),
            {
                "customer_id": customer_id,
                "rule_id": promotion_rule_id,
                "cutoff": cutoff
            }
        ).first()

        if existing:
            if commit_transaction:
                db.rollback()
            return False

        db.execute(
            text("""
                INSERT INTO redemptions
                (customer_id, promotion_rule_id, quote_id, redeemed_at)
                VALUES (:customer_id, :rule_id, :quote_id, NOW())
            """),
            {
                "customer_id": customer_id,
                "rule_id": promotion_rule_id,
                "quote_id": quote_id
            }
        )

        if commit_transaction:
            db.commit()

        return True

    except Exception:
        db.rollback()
        raise