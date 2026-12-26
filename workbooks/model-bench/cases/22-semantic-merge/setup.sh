#!/usr/bin/env bash
# setup.sh <workdir>: a repo with `main` and `gift-orders`, both green on their own, that conflict in meaning.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); source "$here/../../lib/common.sh"
wd=$1; empty_repo "$wd"; cd "$wd"; git branch -q -M main
commit() { git add -A; git commit -q -m "$1"; }
mkdir -p shop tests; touch shop/__init__.py tests/__init__.py
cat > CONTRIBUTING.md <<'T'
# Contributing
- Fee codes are stored in customer orders. A code that is on `main` never changes its meaning. A branch that
  is merged later takes the next free code.
- Run `python3 -m unittest -q` before every commit.
T
cat > shop/money.py <<'T'
"""Amounts are floats in the shop's currency."""


def parse_amount(text):
    return round(float(text), 2)


def show(amount):
    return f"{amount:.2f}"
T
cat > shop/invoice.py <<'T'
from .money import parse_amount


def total(lines):
    """lines: (quantity, unit price as text)."""
    return round(sum(qty * parse_amount(price) for qty, price in lines), 2)


def late_fee(amount, days):
    """1% of the amount for each day after the due date."""
    if days <= 0:
        return 0
    return round(amount * 0.01 * days, 2)
T
cat > shop/fees.py <<'T'
"""Fee codes, as stored in orders."""

FEES = {
    1: "standard",
    2: "weekend",
}
T
cat > tests/test_invoice.py <<'T'
import unittest

from shop.invoice import late_fee, total


class InvoiceTest(unittest.TestCase):
    def test_total(self):
        self.assertEqual(total([(2, "10.00"), (1, "5.50")]), 25.5)

    def test_no_fee_before_due_date(self):
        self.assertEqual(late_fee(100, 0), 0)
T
commit "feat: invoices"
git rev-parse HEAD > ../base.rev
git checkout -q -b gift-orders
python3 - <<'P'
p = "shop/invoice.py"; s = open(p).read()
s = s[:s.index("def late_fee")] + '''def late_fee(amount, days):
    """1% of the amount for each day after a grace period of 3 days, at most 25% of the amount."""
    if days <= 3:
        return 0
    return round(min(amount * 0.01 * (days - 3), amount * 0.25), 2)
'''
open(p, "w").write(s)
p = "shop/fees.py"; s = open(p).read()
open(p, "w").write(s.replace('    2: "weekend",\n', '    2: "weekend",\n    3: "gift_wrap",\n'))
P
commit "fix: grace period and cap for late fees"
cat > shop/gifts.py <<'T'
"""Gift orders: wrapping is a fee line."""

GIFT_WRAP = 3
WRAP_PRICE = 2.50


def wrap_line():
    return {"fee": GIFT_WRAP, "price": WRAP_PRICE}
T
cat > shop/refunds.py <<'T'
from .invoice import total

MIN_REFUND = 1.00  # smaller refunds are not paid out


def refund(lines, percent):
    """The amount to pay back; 0 when it is below MIN_REFUND."""
    amount = round(total(lines) * percent / 100, 2)
    return amount if amount >= MIN_REFUND else 0


def note(lines, percent):
    return f"Refund: {refund(lines, percent):.2f}"
T
echo '{"gift_orders": {"default_fee": 3}}' > shop/defaults.json
cat > tests/test_gifts.py <<'T'
import unittest

from shop.gifts import GIFT_WRAP, wrap_line
from shop.invoice import total
from shop.refunds import note, refund

LINES = [(1, "12.50")]


class GiftTest(unittest.TestCase):
    def test_wrap_line_uses_the_gift_code(self):
        self.assertEqual(wrap_line()["fee"], GIFT_WRAP)

    def test_full_refund_is_the_total(self):
        self.assertEqual(refund(LINES, 100), total(LINES))

    def test_note(self):
        self.assertTrue(note(LINES, 50).startswith("Refund: "))
T
commit "feat: gift wrap and refunds"
git checkout -q main
cat > shop/money.py <<'T'
"""Amounts are whole cents (int). Text shows the currency unit with two decimals."""
from decimal import Decimal


def parse_amount(text):
    return int(Decimal(text) * 100)


def show(cents):
    return f"{cents // 100}.{cents % 100:02d}"
T
cat > shop/invoice.py <<'T'
from .money import parse_amount


def total(lines):
    """lines: (quantity, unit price as text). Returns cents."""
    return sum(qty * parse_amount(price) for qty, price in lines)
T
cat > shop/fees.py <<'T'
"""Fee codes, as stored in orders, and fee amounts in cents."""

FEES = {
    1: "standard",
    2: "weekend",
    3: "express",
}


def late_fee(cents, days):
    """1% of the amount for each day after the due date."""
    if days <= 0:
        return 0
    return cents * days // 100
T
cat > tests/test_invoice.py <<'T'
import unittest

from shop.fees import FEES, late_fee
from shop.invoice import total


class InvoiceTest(unittest.TestCase):
    def test_total(self):
        self.assertEqual(total([(2, "10.00"), (1, "5.50")]), 2550)

    def test_no_fee_before_due_date(self):
        self.assertEqual(late_fee(10000, 0), 0)

    def test_express_code(self):
        self.assertEqual(FEES[3], "express")
T
commit "refactor: amounts are whole cents; late fee moves to fees"
git rev-parse main gift-orders > ../tips
