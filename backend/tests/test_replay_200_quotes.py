from uuid import uuid4

from app.models import (
    Product,
    RuleSetVersion,
    PromotionRule,
    Quote
)

from app.services.quote_service import replay_quotes_bulk

from conftest import TestSessionLocal, test_engine


def test_replay_200_historical_quotes():

    # Ensure required tables exist
    for model in [
        Product,
        RuleSetVersion,
        PromotionRule,
        Quote
    ]:
        model.__table__.create(
            bind=test_engine,
            checkfirst=True
        )

    unique_id = uuid4().hex
    version_number = int(unique_id[:7], 16)

    db = TestSessionLocal()

    created_version_ids = []
    created_quote_ids = []
    created_product_id = None
    previous_active_ids = []

    try:
        # Save previously active versions
        previous_active_ids = [
            row.id
            for row in db.query(RuleSetVersion).filter(
                RuleSetVersion.is_active.is_(True)
            ).all()
        ]

        # Deactivate current version
        db.query(RuleSetVersion).filter(
            RuleSetVersion.is_active.is_(True)
        ).update(
            {"is_active": False},
            synchronize_session=False
        )

        # Create historical version
        old_version = RuleSetVersion(
            version=version_number,
            is_active=True
        )

        db.add(old_version)
        db.flush()

        created_version_ids.append(old_version.id)

        # Create historical promotion
        old_rule = PromotionRule(
            rule_set_version_id=old_version.id,
            name="Historical 10 Percent Discount",
            promotion_type="percentage",
            rule_config={
                "discount_type": "percentage",
                "value": 10,
                "target": "category",
                "category": "shirts"
            },
            priority=1,
            is_active=True
        )

        # Create product
        product = Product(
            name=f"Replay Product {unique_id}",
            category="shirts",
            price_minor=10000
        )

        db.add_all([old_rule, product])
        db.commit()

        old_version_id = old_version.id
        old_rule_id = old_rule.id
        created_product_id = product.id

        # Historical rule snapshot
        historical_rules = [{
            "id": old_rule_id,
            "name": "Historical 10 Percent Discount",
            "promotion_type": "percentage",
            "rule_config": {
                "discount_type": "percentage",
                "value": 10,
                "target": "category",
                "category": "shirts"
            },
            "priority": 1,
            "exclusivity_group": None,
            "is_active": True
        }]

        # Historical cart snapshot
        historical_cart = [{
            "product_id": created_product_id,
            "quantity": 1,
            "unit_price_minor": 10000,
            "category": "shirts",
            "unit_ids": [1]
        }]

        # Create 200 historical quotes in one batch
        historical_quotes = []

        for index in range(200):

            historical_quotes.append(
                Quote(
                    customer_id=f"REPLAY_{unique_id}_{index}",
                    rule_set_version_id=old_version_id,
                    rule_snapshot=historical_rules,
                    cart_snapshot=historical_cart,
                    subtotal_minor=10000,
                    discount_minor=1000,
                    total_minor=9000
                )
            )

        db.add_all(historical_quotes)
        db.commit()

        created_quote_ids = [
            quote.id for quote in historical_quotes
        ]

        # Publish a new promotion version
        db.query(RuleSetVersion).filter(
            RuleSetVersion.is_active.is_(True)
        ).update(
            {"is_active": False},
            synchronize_session=False
        )

        new_version = RuleSetVersion(
            version=version_number + 1,
            is_active=True
        )

        db.add(new_version)
        db.flush()

        created_version_ids.append(new_version.id)

        new_rule = PromotionRule(
            rule_set_version_id=new_version.id,
            name="New 50 Percent Discount",
            promotion_type="percentage",
            rule_config={
                "discount_type": "percentage",
                "value": 50,
                "target": "category",
                "category": "shirts"
            },
            priority=1,
            is_active=True
        )

        db.add(new_rule)
        db.commit()

        # Replay all 200 historical quotes in bulk
        replay_results = replay_quotes_bulk(
            db,
            created_quote_ids
        )

        # Verify all 200 quotes
        assert len(replay_results) == 200

        for result in replay_results:

            assert result["replay_supported"] is True
            assert result["matches_original"] is True

            assert result["subtotal_minor"] == 10000
            assert result["discount_minor"] == 1000
            assert result["total_minor"] == 9000

            assert (
                result["rule_set_version"] == version_number
            )

        assert len(replay_results) == 200

    finally:

        try:
            db.rollback()

            # Delete historical quotes
            if created_quote_ids:
                db.query(Quote).filter(
                    Quote.id.in_(created_quote_ids)
                ).delete(synchronize_session=False)

            # Delete test promotion rules
            if created_version_ids:
                db.query(PromotionRule).filter(
                    PromotionRule.rule_set_version_id.in_(
                        created_version_ids
                    )
                ).delete(synchronize_session=False)

                # Delete test versions
                db.query(RuleSetVersion).filter(
                    RuleSetVersion.id.in_(created_version_ids)
                ).delete(synchronize_session=False)

            # Delete test product
            if created_product_id is not None:
                db.query(Product).filter(
                    Product.id == created_product_id
                ).delete(synchronize_session=False)

            # Restore previously active versions
            if previous_active_ids:
                db.query(RuleSetVersion).filter(
                    RuleSetVersion.id.in_(previous_active_ids)
                ).update(
                    {"is_active": True},
                    synchronize_session=False
                )

            db.commit()

        except Exception:
            db.rollback()
            raise

        finally:
            db.close()