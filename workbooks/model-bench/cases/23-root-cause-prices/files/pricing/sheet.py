from .books import book


def price_sheet(region, day):
    """Rows for the printed sheet, best price first: (sku, min_qty, cents)."""
    rows = []
    for sku, item in sorted(book(region, day).items()):
        tiers = item["tiers"]
        tiers.sort(key=lambda t: t[1])
        rows += [(sku, q, c) for q, c in tiers]
    return rows
