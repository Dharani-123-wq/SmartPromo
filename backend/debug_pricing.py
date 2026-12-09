from app.core.database import SessionLocal
from app.models import RuleSetVersion, PromotionRule
from app.services.promotion_evaluator import generate_candidates
from app.algorithms.pricing_engine import optimize_promotions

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

    cart = [
        {
            "product_id": 1,
            "quantity": 2,
            "unit_price_minor": 20000,
            "category": "shirts",
            "unit_ids": [1, 2]
        }
    ]

    print("\n--- GENERATED CANDIDATES ---")

    candidates = generate_candidates(cart, rules)

    for candidate in candidates:
        print("Rule ID:", candidate.rule_id)
        print("Savings:", candidate.savings_minor)
        print("Units:", candidate.units)
        print("Priority:", candidate.priority)
        print("Exclusivity:", candidate.exclusivity_group)

    print("\n--- OPTIMIZER RESULT ---")

    result = optimize_promotions(candidates)
    print(result)

finally:
    db.close()