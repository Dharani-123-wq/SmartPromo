from app.core.database import SessionLocal
from app.models import RuleSetVersion, PromotionRule
from app.services.quote_service import create_quote

db = SessionLocal()

try:
    version = (
        db.query(RuleSetVersion)
        .filter(RuleSetVersion.is_active.is_(True))
        .one()
    )

    rules = (
        db.query(PromotionRule)
        .filter(
            PromotionRule.rule_set_version_id == version.id,
            PromotionRule.is_active.is_(True)
        )
        .all()
    )

    quote = create_quote(
        db=db,
        customer_id="INTEGRATION_TEST_001",
        subtotal_minor=40000,
        discount_minor=0,
        promotion_rules=rules,
        cart_snapshot=[
            {
                "product_id": 1,
                "quantity": 2,
                "unit_price_minor": 20000,
                "category": "shirts"
            }
        ]
    )

    print("Quote ID:", quote.id)
    print("Subtotal:", quote.subtotal_minor)
    print("Discount:", quote.discount_minor)
    print("Total:", quote.total_minor)

finally:
    db.close()