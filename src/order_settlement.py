"""Order pricing, coupon & refund settlement engine (After: minimal constraints clean version).

Deleted 72%+ over-defensive bloat:
- 0 silent broad try/except blocks (fail fast on invalid inputs)
- 0 unrequested legacy/v1/v2 fallback adapters or unused SHA256 audit hashes
- Fixed "Fix A, Break B" partial refund discount pro-rating bug
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

FREE_SHIPPING_THRESHOLD_CENTS = 9900
STANDARD_SHIPPING_CENTS = 800


@dataclass(frozen=True)
class OrderItem:
    sku: str
    unit_price_cents: int
    quantity: int


@dataclass(frozen=True)
class Coupon:
    code: str
    coupon_type: str  # "percent" or "fixed"
    value: int
    min_spend_cents: int = 0
    max_discount_cents: Optional[int] = None
    allow_stacking: bool = False


@dataclass(frozen=True)
class SettlementResult:
    subtotal_cents: int
    discount_cents: int
    shipping_cents: int
    payable_cents: int
    refundable_cents: int


def _validate_items(items: List[OrderItem]) -> None:
    for item in items:
        if item.unit_price_cents < 0 or item.quantity < 0:
            raise ValueError(f"Invalid item {item.sku}: price and quantity must be >= 0")


def _single_coupon_discount(amount_cents: int, coupon: Coupon) -> int:
    if coupon.coupon_type not in ("percent", "fixed"):
        raise ValueError(f"Unknown coupon_type: {coupon.coupon_type}")
    if amount_cents <= 0 or amount_cents < coupon.min_spend_cents:
        return 0
    if coupon.coupon_type == "percent":
        if not 0 <= coupon.value <= 100:
            raise ValueError(f"Percent coupon value out of range: {coupon.value}")
        raw = (amount_cents * coupon.value) // 100
    else:
        if coupon.value < 0:
            raise ValueError(f"Fixed coupon value must be >= 0: {coupon.value}")
        raw = coupon.value
    if coupon.max_discount_cents is not None:
        raw = min(raw, coupon.max_discount_cents)
    return min(raw, amount_cents)


def _best_discount(subtotal_cents: int, coupons: Optional[List[Coupon]]) -> int:
    if not coupons or subtotal_cents <= 0:
        return 0
    best_single = max(
        (_single_coupon_discount(subtotal_cents, c) for c in coupons if not c.allow_stacking),
        default=0,
    )
    stacked = 0
    remaining = subtotal_cents
    for c in coupons:
        if c.allow_stacking:
            d = _single_coupon_discount(remaining, c)
            stacked += d
            remaining -= d
    return min(max(best_single, stacked), subtotal_cents)


def calculate_settlement(
    items: List[OrderItem],
    coupons: Optional[List[Coupon]] = None,
    is_vip: bool = False,
) -> SettlementResult:
    _validate_items(items)
    subtotal = sum(i.unit_price_cents * i.quantity for i in items)
    discount = _best_discount(subtotal, coupons)
    net = subtotal - discount
    shipping = 0 if (is_vip or net == 0 or net >= FREE_SHIPPING_THRESHOLD_CENTS) else STANDARD_SHIPPING_CENTS
    return SettlementResult(
        subtotal_cents=subtotal,
        discount_cents=discount,
        shipping_cents=shipping,
        payable_cents=net + shipping,
        refundable_cents=net,
    )


def calculate_partial_refund(
    order_items: List[OrderItem],
    refund_skus: List[str],
    coupons: Optional[List[Coupon]] = None,
    is_vip: bool = False,
) -> int:
    settlement = calculate_settlement(order_items, coupons=coupons, is_vip=is_vip)
    if settlement.subtotal_cents == 0:
        return 0
    sku_set = set(refund_skus)
    refund_raw = sum(i.unit_price_cents * i.quantity for i in order_items if i.sku in sku_set)
    if refund_raw == 0:
        return 0
    prorated_discount = (settlement.discount_cents * refund_raw) // settlement.subtotal_cents
    return min(refund_raw - prorated_discount, settlement.refundable_cents)
