from app.core.database import SessionLocal
from app.models import Product, RuleSetVersion, PromotionRule

db = SessionLocal()

try:
    product = db.query(Product).filter(Product.id == 1).first()

    active_version = (
        db.query(RuleSetVersion)
        .filter(RuleSetVersion.is_active.is_(True))
        .one_or_none()
    )

    print("\n--- PRODUCT DETAILS ---")

    if product:
        print("Product ID:", product.id)
        print("Product Name:", product.name)
        print("Product Category:", product.category)
    else:
        print("Product not found")

    print("\n--- ACTIVE RULE VERSION ---")

    if active_version:
        print("Version:", active_version.version)
        print("Version ID:", active_version.id)

        rules = (
            db.query(PromotionRule)
            .filter(
                PromotionRule.rule_set_version_id == active_version.id
            )
            .all()
        )

        for rule in rules:
            print("\nRule ID:", rule.id)
            print("Name:", rule.name)
            print("Promotion Type:", rule.promotion_type)
            print("Rule Config:", rule.rule_config)
            print("Active:", rule.is_active)
    else:
        print("No active version found")

finally:
    db.close()