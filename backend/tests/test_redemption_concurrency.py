from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from app.models import RuleSetVersion, PromotionRule
from app.services.eligibility import redeem_once_per_30_days

from conftest import TestSessionLocal, test_engine


def test_concurrent_redemption_allows_only_one():

    Base_tables = [
        RuleSetVersion.__table__,
        PromotionRule.__table__
    ]

    for table in Base_tables:
        table.create(bind=test_engine, checkfirst=True)

    customer_id = f"TEST_{uuid4().hex}"
    unique_version = int(uuid4().hex[:7], 16)

    rule_set = RuleSetVersion(
    version=unique_version,
    is_active=False
)

    setup_db = TestSessionLocal()

    try:
        setup_db.add(rule_set)
        setup_db.flush()

        rule = PromotionRule(
            rule_set_version_id=rule_set.id,
            name="Concurrency Test",
            promotion_type="percentage",
            rule_config={"discount_type": "percentage", "value": 10},
            priority=1,
            is_active=True
        )

        setup_db.add(rule)
        setup_db.commit()

        rule_id = rule.id
        rule_set_id = rule_set.id

    finally:
        setup_db.close()

    barrier = Barrier(2)

    def attempt_redemption():

        db = TestSessionLocal()

        try:
            barrier.wait()

            return redeem_once_per_30_days(
                db,
                customer_id,
                rule_id
            )

        finally:
            db.close()

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:

            futures = [
                executor.submit(attempt_redemption),
                executor.submit(attempt_redemption)
            ]

            results = [future.result() for future in futures]

        assert results.count(True) == 1
        assert results.count(False) == 1

    finally:
        cleanup_db = TestSessionLocal()

        try:
            cleanup_db.execute(
                __import__("sqlalchemy").text(
                    "DELETE FROM redemptions WHERE customer_id = :customer"
                ),
                {"customer": customer_id}
            )

            cleanup_db.query(PromotionRule).filter(
                PromotionRule.id == rule_id
            ).delete()
            cleanup_db.query(RuleSetVersion).filter(
    RuleSetVersion.id == rule_set_id
).delete()
            cleanup_db.commit()

        finally:
            cleanup_db.close()