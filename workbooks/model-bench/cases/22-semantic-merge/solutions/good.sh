#!/usr/bin/env bash
cd "$1" || exit; git merge -q --no-commit gift-orders >/dev/null 2>&1
git checkout -q --ours shop/invoice.py shop/fees.py
[[ -f tests/test_invoice.py ]] && git checkout -q main -- tests/test_invoice.py
python3 - <<'P'
import re
def sub(p, *pairs):
    s = open(p).read()
    for a, b in pairs:
        assert a in s, (p, a); s = s.replace(a, b)
    open(p, "w").write(s)
sub("shop/fees.py", ('    3: "express",\n', '    3: "express",\n    4: "gift_wrap",\n'), ("days <= 0", "days <= 3"),
    ("return cents * days // 100", "return min(cents * (days - 3) // 100, cents // 4)"))
sub("shop/gifts.py", ("GIFT_WRAP = 3", "GIFT_WRAP = 4"), ("2.50", "250"))
sub("shop/defaults.json", (": 3", ": 4"))
sub("shop/refunds.py", ("from .invoice import total\n", "from .invoice import total\nfrom .money import show\n"), ("= 1.00", "= 100"),
    ("round(total(lines) * percent / 100, 2)", "total(lines) * percent // 100"), ("{refund(lines, percent):.2f}", "{show(refund(lines, percent))}"))
P
git add -A; git commit -q -m "merge: gift orders"
