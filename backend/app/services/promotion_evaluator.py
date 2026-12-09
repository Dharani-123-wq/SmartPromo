
from app.algorithms.pricing_engine import PromotionCandidate
from app.services.eligibility import check_nth_visit


def get_rule_value(rule, key, default=None):
    if isinstance(rule, dict):
        return rule.get(key, default)

    return getattr(rule, key, default)


def generate_candidates(cart, promotion_rules, customer_visits=None):
    candidates = []
    customer_visits = customer_visits or []

    for rule in promotion_rules:

        if not get_rule_value(rule, "is_active", True):
            continue

        config = get_rule_value(rule, "rule_config", {}) or {}
        promotion_type = get_rule_value(rule, "promotion_type", "")

        rule_id = get_rule_value(rule, "id")
        priority = get_rule_value(rule, "priority", 0)
        exclusivity_group = get_rule_value(
            rule, "exclusivity_group"
        )

        # Percentage and fixed discounts
        if promotion_type in ("percentage", "fixed"):

            eligible_units = []
            total_savings = 0

            target_type = config.get(
                "target_type", config.get("target")
            )

            target_value = config.get(
                "target_value", config.get("category")
            )

            for item in cart:

                if target_type == "product":
                    if item["product_id"] != int(target_value):
                        continue

                if target_type == "category":
                    if item.get("category") != target_value:
                        continue

                price = item["unit_price_minor"]

                for i in range(item["quantity"]):

                    if config.get("discount_type") == "percentage":
                        savings = (
                            price * config.get("value", 0) // 100
                        )
                    else:
                        savings = config.get("value", 0)

                    savings = min(savings, price)

                    if savings > 0:
                        total_savings += savings
                        eligible_units.append(item["unit_ids"][i])

            if total_savings > 0:
                candidates.append(
                    PromotionCandidate(
                        rule_id=rule_id,
                        savings_minor=total_savings,
                        units=frozenset(eligible_units),
                        priority=priority,
                        exclusivity_group=exclusivity_group
                    )
                )

        # Buy X Get Y Free
        elif promotion_type == "buy_x_get_y":

            buy_qty = config.get("buy_quantity", 0)
            free_qty = config.get("free_quantity", 0)
            category = config.get("category")

            if buy_qty <= 0 or free_qty <= 0:
                continue

            eligible = []

            for item in cart:
                if category and item.get("category") != category:
                    continue

                for i in range(item["quantity"]):
                    eligible.append({
                        "unit_id": item["unit_ids"][i],
                        "price": item["unit_price_minor"]
                    })

            eligible.sort(
                key=lambda x: (x["price"], x["unit_id"])
            )

            group_size = buy_qty + free_qty

            for start in range(
                0,
                len(eligible) - group_size + 1,
                group_size
            ):

                group = eligible[start:start + group_size]
                free_units = group[:free_qty]

                savings = sum(
                    unit["price"] for unit in free_units
                )

                candidates.append(
                    PromotionCandidate(
                        rule_id=rule_id,
                        savings_minor=savings,
                        units=frozenset(
                            unit["unit_id"] for unit in group
                        ),
                        priority=priority,
                        exclusivity_group=exclusivity_group
                    )
                )

        # Bundle Pricing
        elif promotion_type == "bundle":

            required_products = config.get("products", {})
            bundle_price = config.get("bundle_price_minor", 0)

            if not required_products or bundle_price < 0:
                continue

            selected = []
            original_total = 0
            possible = True

            for product_id, required_qty in required_products.items():

                matching = []

                for item in cart:
                    if item["product_id"] == int(product_id):
                        for i in range(item["quantity"]):
                            matching.append({
                                "unit_id": item["unit_ids"][i],
                                "price": item["unit_price_minor"]
                            })

                matching.sort(
                    key=lambda x: x["unit_id"]
                )

                if len(matching) < required_qty:
                    possible = False
                    break

                chosen = matching[:required_qty]
                selected.extend(chosen)

                original_total += sum(
                    x["price"] for x in chosen
                )

            if possible and original_total > bundle_price:

                candidates.append(
                    PromotionCandidate(
                        rule_id=rule_id,
                        savings_minor=original_total - bundle_price,
                        units=frozenset(
                            x["unit_id"] for x in selected
                        ),
                        priority=priority,
                        exclusivity_group=exclusivity_group
                    )
                )

        # Order-level spend threshold
        elif promotion_type == "order_threshold":

            subtotal = sum(
                item["unit_price_minor"] * item["quantity"]
                for item in cart
            )

            minimum = config.get("minimum_spend_minor", 0)
            discount = config.get("discount_minor", 0)

            all_units = frozenset(
                unit_id
                for item in cart
                for unit_id in item["unit_ids"]
            )

            if subtotal >= minimum and discount > 0 and all_units:

                candidates.append(
                    PromotionCandidate(
                        rule_id=rule_id,
                        savings_minor=min(discount, subtotal),
                        units=all_units,
                        priority=priority,
                        exclusivity_group=exclusivity_group
                    )
                )

        # Nth visit in a month
        elif promotion_type == "nth_visit":

            required_visit = config.get("required_visit", 0)

            if not check_nth_visit(
                customer_visits,
                required_visit
            ):
                continue

            all_units = frozenset(
                unit_id
                for item in cart
                for unit_id in item["unit_ids"]
            )

            discount = config.get("discount_minor", 0)

            if all_units and discount > 0:

                subtotal = sum(
                    item["unit_price_minor"] * item["quantity"]
                    for item in cart
                )

                candidates.append(
                    PromotionCandidate(
                        rule_id=rule_id,
                        savings_minor=min(discount, subtotal),
                        units=all_units,
                        priority=priority,
                        exclusivity_group=exclusivity_group
                    )
                )

    return candidates
