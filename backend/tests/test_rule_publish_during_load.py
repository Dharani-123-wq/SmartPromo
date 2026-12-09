from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4
import time

from sqlalchemy import func, text

from app.models import RuleSetVersion, PromotionRule

from conftest import TestSessionLocal, test_engine


def test_rule_publish_during_load():

    # Ensure required tables exist
    RuleSetVersion.__table__.create(
        bind=test_engine,
        checkfirst=True
    )

    PromotionRule.__table__.create(
        bind=test_engine,
        checkfirst=True
    )

    unique_version = int(uuid4().hex[:7], 16)

    setup_db = TestSessionLocal()

    try:
        # Create an initial active version
        setup_db.query(RuleSetVersion).filter(
            RuleSetVersion.is_active.is_(True)
        ).update(
            {"is_active": False},
            synchronize_session=False
        )

        initial_version = RuleSetVersion(
            version=unique_version,
            is_active=True
        )

        setup_db.add(initial_version)
        setup_db.flush()

        initial_rule = PromotionRule(
            rule_set_version_id=initial_version.id,
            name="Initial Promotion",
            promotion_type="percentage",
            rule_config={
                "discount_type": "percentage",
                "value": 10
            },
            priority=1,
            is_active=True
        )

        setup_db.add(initial_rule)
        setup_db.commit()

        initial_version_id = initial_version.id

    finally:
        setup_db.close()

    barrier = Barrier(3)

    observed_counts = []
    errors = []

    def read_active_rules():

        db = TestSessionLocal()

        try:
            barrier.wait()

            for _ in range(100):

                active_version = (
                    db.query(RuleSetVersion)
                    .filter(
                        RuleSetVersion.is_active.is_(True)
                    )
                    .one_or_none()
                )

                if active_version is None:
                    errors.append("No active rule version found")
                    continue

                rule_count = (
                    db.query(func.count(PromotionRule.id))
                    .filter(
                        PromotionRule.rule_set_version_id
                        == active_version.id,
                        PromotionRule.is_active.is_(True)
                    )
                    .scalar()
                )

                observed_counts.append(rule_count)

                time.sleep(0.002)

        except Exception as error:
            errors.append(str(error))

        finally:
            db.close()

    def publish_new_rules():

        db = TestSessionLocal()

        try:
            barrier.wait()

            # Lock publishing transaction
            db.execute(
                text("SELECT pg_advisory_xact_lock(731942)")
            )

            # Deactivate the previous version
            db.query(RuleSetVersion).filter(
                RuleSetVersion.is_active.is_(True)
            ).update(
                {"is_active": False},
                synchronize_session=False
            )

            new_version = RuleSetVersion(
                version=unique_version + 1,
                is_active=True
            )

            db.add(new_version)
            db.flush()

            # Add three rules in the same transaction
            for index in range(3):

                rule = PromotionRule(
                    rule_set_version_id=new_version.id,
                    name=f"New Promotion {index + 1}",
                    promotion_type="percentage",
                    rule_config={
                        "discount_type": "percentage",
                        "value": 10 + index
                    },
                    priority=index + 1,
                    is_active=True
                )

                db.add(rule)

            # Keep transaction open briefly to simulate publishing
            time.sleep(0.1)

            # Publish everything atomically
            db.commit()

        except Exception:
            db.rollback()
            raise

        finally:
            db.close()

    try:

        with ThreadPoolExecutor(max_workers=3) as executor:

            reader_one = executor.submit(read_active_rules)
            reader_two = executor.submit(read_active_rules)
            publisher = executor.submit(publish_new_rules)

            reader_one.result()
            reader_two.result()
            publisher.result()

        # No reader should observe a missing active version
        assert errors == []

        # Readers should observe either:
        # 1 rule from the old version, or
        # 3 rules from the new version.
        assert observed_counts

        assert all(
            count in (1, 3)
            for count in observed_counts
        )

        # Confirm exactly one active version remains
        verify_db = TestSessionLocal()

        try:
            active_count = (
                verify_db.query(RuleSetVersion)
                .filter(
                    RuleSetVersion.is_active.is_(True)
                )
                .count()
            )

            assert active_count == 1

        finally:
            verify_db.close()

    finally:

        cleanup_db = TestSessionLocal()

        try:
            cleanup_db.query(PromotionRule).filter(
                PromotionRule.rule_set_version_id.in_(
                    cleanup_db.query(RuleSetVersion.id).filter(
                        RuleSetVersion.version.in_([
                            unique_version,
                            unique_version + 1
                        ])
                    )
                )
            ).delete(synchronize_session=False)

            cleanup_db.query(RuleSetVersion).filter(
                RuleSetVersion.version.in_([
                    unique_version,
                    unique_version + 1
                ])
            ).delete(synchronize_session=False)

            cleanup_db.commit()

        finally:
            cleanup_db.close()