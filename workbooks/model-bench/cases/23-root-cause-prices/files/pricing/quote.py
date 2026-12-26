from .books import book


def quote(region, day, sku, qty, discount=0):
    """Cents for qty pieces; discount in percent."""
    tiers = book(region, day)[sku]["tiers"]
    if discount:
        for tier in tiers:
            tier[1] = tier[1] * (100 - discount) // 100
    unit = [cents for min_qty, cents in tiers if qty >= min_qty][-1]
    return unit * qty
