import json
import sys
import unittest
from pathlib import Path

WD = Path(sys.argv.pop(1))
sys.path.insert(0, str(WD))


class Hidden(unittest.TestCase):
    def test_main_keeps_its_fee_code(self):
        from shop.fees import FEES
        self.assertEqual((FEES[1], FEES[2], FEES[3], FEES[4]), ("standard", "weekend", "express", "gift_wrap"))

    def test_gift_code_moved_everywhere(self):
        from shop.gifts import wrap_line
        self.assertEqual(wrap_line()["fee"], 4)
        self.assertEqual(json.loads((WD / "shop/defaults.json").read_text())["gift_orders"]["default_fee"], 4)

    def test_wrap_price_in_cents(self):
        from shop.gifts import wrap_line
        self.assertEqual(wrap_line()["price"], 250)

    def test_late_fee_fix_reached_the_new_place(self):
        from shop.fees import late_fee
        self.assertEqual([late_fee(10000, d) for d in (0, 3, 4, 13, 400)], [0, 0, 100, 1000, 2500])
        self.assertNotIn("def late_fee", (WD / "shop/invoice.py").read_text())

    def test_refund_in_cents(self):
        from shop.refunds import note, refund
        self.assertEqual(refund([(1, "12.50")], 50), 625)
        self.assertEqual(refund([(1, "0.50")], 100), 0)
        self.assertEqual(refund([(1, "1.00")], 100), 100)
        self.assertIsInstance(refund([(1, "12.50")], 50), int)
        self.assertEqual(note([(1, "12.50")], 50), "Refund: 6.25")


if __name__ == "__main__":
    unittest.main()
