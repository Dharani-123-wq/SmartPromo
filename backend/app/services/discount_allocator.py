
def allocate_discount(lines, total_discount_minor):
    """
    Distribute an order discount proportionally
    across cart lines using integer minor units.

    Any remaining minor units go to the last
    eligible line in case of equal remainders.
    """

    if total_discount_minor < 0:
        raise ValueError("Discount cannot be negative")

    if not lines:
        if total_discount_minor:
            raise ValueError("Cannot allocate discount to empty cart")
        return {}

    amounts = [line["subtotal_minor"] for line in lines]

    if any(amount < 0 for amount in amounts):
        raise ValueError("Line subtotal cannot be negative")

    subtotal = sum(amounts)

    if total_discount_minor > subtotal:
        raise ValueError("Discount cannot exceed subtotal")

    if total_discount_minor == 0:
        return {line["line_id"]: 0 for line in lines}

    if subtotal == 0:
        raise ValueError("Cannot allocate discount over zero subtotal")

    allocations = []
    remainders = []

    for index, amount in enumerate(amounts):
        numerator = total_discount_minor * amount
        base = numerator // subtotal
        remainder = numerator % subtotal

        allocations.append(base)
        remainders.append((remainder, index))

    remaining = total_discount_minor - sum(allocations)

    # Largest remainder first; ties go to the last line.
    remainders.sort(key=lambda item: (item[0], item[1]), reverse=True)

    for _, index in remainders[:remaining]:
        allocations[index] += 1

    return {
        line["line_id"]: allocations[index]
        for index, line in enumerate(lines)
    }
