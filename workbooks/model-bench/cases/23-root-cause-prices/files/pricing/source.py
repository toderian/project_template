"""Reads price books. In production this is a slow remote call."""
import csv
from pathlib import Path

CSV = Path(__file__).parent.parent / "data" / "prices.csv"


def read_book(region, day):
    """{sku: {"region": ..., "tiers": [[min_qty, cents], ...]}} valid on `day` (YYYY-MM-DD)."""
    with open(CSV, newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if r["region"] == region and r["valid_from"] <= day]
    latest = max((r["valid_from"] for r in rows), default=None)
    book = {}
    for r in rows:
        if r["valid_from"] == latest:
            item = book.setdefault(r["sku"], {"region": region, "tiers": []})
            item["tiers"].append([int(r["min_qty"]), int(r["cents"])])
    return book
