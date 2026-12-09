def calculate_line_refund(
    line_subtotal_minor: int,
    allocated_discount_minor: int
) -> int:

    if line_subtotal_minor < 0:
        raise ValueError("Line subtotal cannot be negative")

    if allocated_discount_minor < 0:
        raise ValueError("Discount cannot be negative")

    if allocated_discount_minor > line_subtotal_minor:
        raise ValueError("Discount cannot exceed line subtotal")

    return line_subtotal_minor - allocated_discount_minor


def calculate_partial_refund(
    quantity: int,
    unit_price_minor: int,
    total_discount_minor: int,
    return_quantity: int
) -> int:
    """
    Calculate refund for a partial quantity.

    Discount is distributed across units in integer
    minor units. Any remainder goes to the last unit.
    """

    if quantity <= 0:
        raise ValueError("Quantity must be positive")

    if return_quantity <= 0 or return_quantity > quantity:
        raise ValueError("Invalid return quantity")

    if unit_price_minor < 0 or total_discount_minor < 0:
        raise ValueError("Price and discount cannot be negative")

    subtotal = quantity * unit_price_minor

    if total_discount_minor > subtotal:
        raise ValueError("Discount cannot exceed subtotal")

    base_discount, remainder = divmod(
        total_discount_minor, quantity
    )

    # First units receive the base discount.
    # Remaining minor units go to the last units.
    first_remainder_unit = quantity - remainder

    refund = 0

    for index in range(return_quantity):
        unit_discount = base_discount

        if index >= first_remainder_unit:
            unit_discount += 1

        refund += unit_price_minor - unit_discount

    return refund