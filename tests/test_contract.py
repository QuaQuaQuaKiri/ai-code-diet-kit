"""Constraint 1: Minimal Black-Box Contract Tests (8 invariants).

No fragile mocks of internal helper functions.
Only lock the externally observable business invariants so:
- Any "Fix A, Break B" regression fails immediately;
- You can safely delete 70%+ bloated internal code with full confidence.
"""

import unittest
from src.order_settlement import (
    Coupon,
    OrderItem,
    calculate_partial_refund,
    calculate_settlement,
)


class TestOrderSettlementContract(unittest.TestCase):
    def test_01_basic_order_with_shipping(self):
        items = [OrderItem(sku="A1", unit_price_cents=3000, quantity=2)]
        res = calculate_settlement(items)
        self.assertEqual(res.subtotal_cents, 6000)
        self.assertEqual(res.discount_cents, 0)
        self.assertEqual(res.shipping_cents, 800)
        self.assertEqual(res.payable_cents, 6800)

    def test_02_free_shipping_threshold_at_99_yuan(self):
        items = [OrderItem(sku="A1", unit_price_cents=9900, quantity=1)]
        res = calculate_settlement(items)
        self.assertEqual(res.shipping_cents, 0)
        self.assertEqual(res.payable_cents, 9900)

    def test_03_vip_always_free_shipping(self):
        items = [OrderItem(sku="A1", unit_price_cents=1500, quantity=1)]
        res = calculate_settlement(items, is_vip=True)
        self.assertEqual(res.shipping_cents, 0)
        self.assertEqual(res.payable_cents, 1500)

    def test_04_coupon_stacking_vs_single_best(self):
        items = [OrderItem(sku="A1", unit_price_cents=10000, quantity=2)]  # 20000
        coupons = [
            Coupon(code="BIG", coupon_type="fixed", value=3500, allow_stacking=False),
            Coupon(code="S1", coupon_type="percent", value=10, allow_stacking=True),  # 2000
            Coupon(code="S2", coupon_type="fixed", value=1000, allow_stacking=True),  # +1000 = 3000
        ]
        res = calculate_settlement(items, coupons=coupons)
        self.assertEqual(res.discount_cents, 3500)
        self.assertEqual(res.payable_cents, 16500)

    def test_05_discount_never_exceeds_subtotal(self):
        items = [OrderItem(sku="A1", unit_price_cents=2000, quantity=1)]
        coupons = [Coupon(code="HUGE", coupon_type="fixed", value=9999)]
        res = calculate_settlement(items, coupons=coupons)
        self.assertEqual(res.discount_cents, 2000)
        self.assertEqual(res.payable_cents, 0)

    def test_06_partial_refund_prorates_discount_fairly(self):
        """Catches the classic 'Fix A, Break B' bug!

        Order: A1 (6000) + B1 (14000) = 20000; fixed coupon = 4000 (20% effective discount).
        Refunding A1 alone MUST refund 6000 - 1200 = 4800, NOT 6000 - 4000 = 2000!
        """
        items = [
            OrderItem(sku="A1", unit_price_cents=6000, quantity=1),
            OrderItem(sku="B1", unit_price_cents=14000, quantity=1),
        ]
        coupons = [Coupon(code="OFF40", coupon_type="fixed", value=4000)]
        refund = calculate_partial_refund(items, refund_skus=["A1"], coupons=coupons)
        self.assertEqual(refund, 4800)

    def test_07_invalid_negative_price_must_fail_fast(self):
        """Fail fast on corrupt input instead of silently clamping to 0."""
        items = [OrderItem(sku="BAD", unit_price_cents=-500, quantity=1)]
        with self.assertRaises(ValueError):
            calculate_settlement(items)

    def test_08_unknown_coupon_type_must_fail_fast(self):
        """Fail fast on unknown coupon type instead of silently returning 0."""
        items = [OrderItem(sku="A1", unit_price_cents=5000, quantity=1)]
        coupons = [Coupon(code="WEIRD", coupon_type="mystery_discount", value=500)]
        with self.assertRaises(ValueError):
            calculate_settlement(items, coupons=coupons)


if __name__ == "__main__":
    unittest.main()
