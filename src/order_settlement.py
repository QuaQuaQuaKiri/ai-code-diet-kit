"""Order pricing, coupon & refund settlement engine (Before: AI over-defensive bloat version).

Simulated realistic state after 3 rounds of unconstrained Vibe Coding:
- Silent try/except blocks swallowing real bugs
- Unrequested legacy/v1/v2 compatibility fallbacks
- Meaningless payload checksum hashing & redundant validators
- Duplicated rounding/normalization helpers
- Hidden regression ("Fix A, Break B"): fixing coupon stacking broke partial refund math
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple, Union

logger = logging.getLogger(__name__)

# Unrequested compatibility flags added by AI "just in case"
ENABLE_LEGACY_V1_FALLBACK = True
ENABLE_LEGACY_V2_COMPAT = True
ENABLE_SHADOW_CHECKSUM_AUDIT = True
DEFAULT_FALLBACK_CURRENCY = "CNY"
MAX_SAFE_RETRIES = 3


@dataclass
class OrderItem:
    sku: str
    unit_price_cents: int
    quantity: int
    category: str = "general"
    legacy_price_yuan: Optional[float] = None
    extra_meta: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Coupon:
    code: str
    coupon_type: str  # "percent" or "fixed"
    value: int  # percent (e.g., 15 means 15% off) or fixed cents
    min_spend_cents: int = 0
    max_discount_cents: Optional[int] = None
    allow_stacking: bool = False
    legacy_mode: Optional[str] = None


@dataclass
class SettlementResult:
    subtotal_cents: int
    discount_cents: int
    shipping_cents: int
    payable_cents: int
    refundable_cents: int
    audit_hash: str = ""
    warnings: List[str] = field(default_factory=list)
    compat_notes: List[str] = field(default_factory=list)


def _compute_payload_checksum(payload: Dict[str, Any]) -> str:
    """Meaningless SHA256 audit hash added by AI without any consumer."""
    try:
        serialized = json.dumps(payload, sort_keys=True, default=str)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()[:16]
    except Exception:
        return "0000000000000000"


def _safe_int_cast_v1(val: Any, default: int = 0) -> int:
    """Defensive wrapper #1 swallowing type bugs silently."""
    try:
        if val is None:
            return default
        if isinstance(val, bool):
            return int(val)
        if isinstance(val, (int, float)):
            if math.isnan(float(val)) or math.isinf(float(val)):
                return default
            return int(round(float(val)))
        if isinstance(val, str):
            cleaned = val.strip().replace(",", "")
            if not cleaned:
                return default
            return int(round(float(cleaned)))
        return default
    except Exception:
        return default


def _safe_int_cast_v2(val: Any, fallback: int = 0) -> int:
    """Duplicated defensive wrapper #2 generated in round 2."""
    try:
        if val is None:
            return fallback
        res = int(val)
        return res if res >= 0 else fallback
    except Exception:
        return fallback


def _normalize_item_legacy_compat(item: Any) -> Tuple[int, int, str]:
    """Unrequested v1/v2 dict & object compatibility layer."""
    warnings_unused: List[str] = []
    try:
        if isinstance(item, OrderItem):
            price = _safe_int_cast_v1(item.unit_price_cents, 0)
            if price <= 0 and ENABLE_LEGACY_V1_FALLBACK and item.legacy_price_yuan is not None:
                try:
                    price = int(round(float(item.legacy_price_yuan) * 100))
                except Exception:
                    price = 0
            qty = _safe_int_cast_v2(item.quantity, 0)
            cat = str(item.category or "general")
            return price, qty, cat
        if isinstance(item, dict) and ENABLE_LEGACY_V2_COMPAT:
            price = _safe_int_cast_v1(
                item.get("unit_price_cents") or item.get("price_cents") or item.get("price"),
                0,
            )
            qty = _safe_int_cast_v2(item.get("quantity") or item.get("qty"), 1)
            cat = str(item.get("category") or "general")
            warnings_unused.append("used_legacy_dict_compat")
            return price, qty, cat
    except Exception:
        pass
    return 0, 0, "general"


def _validate_items_defensive(items: Any) -> Tuple[bool, List[str]]:
    """Over-defensive pre-check that still swallows malformed inputs instead of failing fast."""
    notes: List[str] = []
    try:
        if items is None:
            notes.append("items is None, fallback to empty")
            return True, notes
        if not isinstance(items, (list, tuple)):
            notes.append("items not list, fallback to empty")
            return True, notes
        for idx, it in enumerate(items):
            try:
                p, q, _ = _normalize_item_legacy_compat(it)
                if p < 0 or q < 0:
                    notes.append(f"item[{idx}] negative value auto-clamped")
            except Exception:
                notes.append(f"item[{idx}] parse error ignored")
    except Exception:
        pass
    return True, notes


def _normalize_coupon_legacy(coupon: Any) -> Optional[Coupon]:
    """Unrequested dict/string/object coupon adapter."""
    try:
        if coupon is None:
            return None
        if isinstance(coupon, Coupon):
            return coupon
        if isinstance(coupon, dict) and ENABLE_LEGACY_V2_COMPAT:
            return Coupon(
                code=str(coupon.get("code", "LEGACY")),
                coupon_type=str(coupon.get("coupon_type", coupon.get("type", "fixed"))),
                value=_safe_int_cast_v1(coupon.get("value", 0)),
                min_spend_cents=_safe_int_cast_v1(coupon.get("min_spend_cents", 0)),
                max_discount_cents=coupon.get("max_discount_cents"),
                allow_stacking=bool(coupon.get("allow_stacking", False)),
            )
    except Exception:
        return None
    return None


def _compute_subtotal_with_fallback(items: List[Any]) -> Tuple[int, List[str]]:
    subtotal = 0
    notes: List[str] = []
    try:
        for item in items or []:
            try:
                price, qty, _ = _normalize_item_legacy_compat(item)
                if price < 0:
                    notes.append("clamped negative price")
                    price = 0
                if qty < 0:
                    notes.append("clamped negative qty")
                    qty = 0
                line_total = price * qty
                subtotal += line_total
            except Exception:
                notes.append("skipped broken item silently")
                continue
    except Exception:
        pass
    return subtotal, notes


def _compute_single_coupon_discount(subtotal_cents: int, coupon: Coupon) -> int:
    """Calculate single coupon discount with bloated nested try/except guards."""
    try:
        if subtotal_cents <= 0:
            return 0
        if subtotal_cents < _safe_int_cast_v1(coupon.min_spend_cents, 0):
            return 0
        raw_discount = 0
        ctype = str(coupon.coupon_type or "").strip().lower()
        if ctype in ("percent", "pct", "percentage", "legacy_pct"):
            pct = _safe_int_cast_v1(coupon.value, 0)
            if pct < 0:
                pct = 0
            if pct > 100:
                pct = 100
            raw_discount = (subtotal_cents * pct) // 100
        elif ctype in ("fixed", "flat", "amount", "legacy_fixed"):
            raw_discount = max(0, _safe_int_cast_v1(coupon.value, 0))
        else:
            # Silent fallback instead of raising ValueError on unknown coupon type
            return 0

        if coupon.max_discount_cents is not None:
            cap = _safe_int_cast_v1(coupon.max_discount_cents, raw_discount)
            if cap >= 0:
                raw_discount = min(raw_discount, cap)
        return min(raw_discount, subtotal_cents)
    except Exception:
        return 0


def _compute_total_discount_round3(
    subtotal_cents: int,
    coupons: Optional[List[Any]],
) -> Tuple[int, List[str]]:
    """Round 3 AI patch for coupon stacking (adds redundant loops & fallbacks)."""
    notes: List[str] = []
    if not coupons:
        return 0, notes
    normalized: List[Coupon] = []
    try:
        for raw_c in coupons:
            c = _normalize_coupon_legacy(raw_c)
            if c is not None:
                normalized.append(c)
    except Exception:
        pass

    if not normalized:
        return 0, notes

    # AI tried to fix coupon stacking by splitting stackable vs non-stackable
    stackable = [c for c in normalized if c.allow_stacking]
    non_stackable = [c for c in normalized if not c.allow_stacking]

    best_single = 0
    for c in non_stackable:
        d = _compute_single_coupon_discount(subtotal_cents, c)
        if d > best_single:
            best_single = d

    stacked_total = 0
    remaining = subtotal_cents
    for c in stackable:
        d = _compute_single_coupon_discount(remaining, c)
        stacked_total += d
        remaining = max(0, remaining - d)

    # Pick whichever gives larger discount
    chosen = max(best_single, stacked_total)
    if chosen > subtotal_cents:
        notes.append("discount exceeded subtotal, clamped")
        chosen = subtotal_cents
    return chosen, notes


def _compute_shipping_defensive(
    subtotal_cents: int,
    discount_cents: int,
    is_vip: bool = False,
    region: str = "CN",
) -> int:
    """Free shipping if net >= 9900 cents (99 CNY) or VIP; else 800 cents."""
    try:
        if is_vip:
            return 0
        net = max(0, subtotal_cents - discount_cents)
        if net == 0:
            return 0
        if net >= 9900:
            return 0
        if region == "LEGACY_FREE" and ENABLE_LEGACY_V1_FALLBACK:
            return 0
        return 800
    except Exception:
        return 800


def calculate_settlement(
    items: List[OrderItem],
    coupons: Optional[List[Coupon]] = None,
    is_vip: bool = False,
    region: str = "CN",
) -> SettlementResult:
    """Main entry: bloated with compatibility adapters, silent try/except and audit hashing."""
    warnings: List[str] = []
    compat_notes: List[str] = []

    _, val_notes = _validate_items_defensive(items)
    compat_notes.extend(val_notes)

    subtotal, sub_notes = _compute_subtotal_with_fallback(items)
    compat_notes.extend(sub_notes)

    discount, disc_notes = _compute_total_discount_round3(subtotal, coupons)
    warnings.extend(disc_notes)

    shipping = _compute_shipping_defensive(subtotal, discount, is_vip=is_vip, region=region)
    payable = max(0, subtotal - discount + shipping)
    refundable = max(0, subtotal - discount)

    audit_hash = ""
    if ENABLE_SHADOW_CHECKSUM_AUDIT:
        audit_hash = _compute_payload_checksum(
            {
                "ts_day": datetime.utcnow().strftime("%Y-%m-%d"),
                "subtotal": subtotal,
                "discount": discount,
                "shipping": shipping,
                "payable": payable,
            }
        )

    return SettlementResult(
        subtotal_cents=subtotal,
        discount_cents=discount,
        shipping_cents=shipping,
        payable_cents=payable,
        refundable_cents=refundable,
        audit_hash=audit_hash,
        warnings=warnings,
        compat_notes=compat_notes,
    )


def calculate_partial_refund(
    order_items: List[OrderItem],
    refund_skus: List[str],
    coupons: Optional[List[Coupon]] = None,
    is_vip: bool = False,
) -> int:
    """Calculate partial refund for selected SKUs.

    BUG ("Fix A, Break B"):
    When AI patched coupon stacking in round 3, it subtracted the FULL order discount
    from the partial refunded item subtotal instead of pro-rating the discount!
    AND wrapped it in try/except returning 0 on error.
    """
    try:
        settlement = calculate_settlement(order_items, coupons=coupons, is_vip=is_vip)
        if settlement.subtotal_cents <= 0:
            return 0

        refund_sku_set = set(refund_skus or [])
        refund_raw_cents = 0
        for item in order_items:
            try:
                price, qty, _ = _normalize_item_legacy_compat(item)
                sku = getattr(item, "sku", None) or (item.get("sku") if isinstance(item, dict) else "")
                if sku in refund_sku_set:
                    refund_raw_cents += price * qty
            except Exception:
                continue

        if refund_raw_cents <= 0:
            return 0

        # BUG introduced during AI's round-3 coupon patch:
        # Subtracts entire order discount instead of proportional share!
        refund_amount = refund_raw_cents - settlement.discount_cents
        if refund_amount < 0:
            # Silent clamp hides the negative bug!
            return 0
        return min(refund_amount, settlement.refundable_cents)
    except Exception:
        return 0


def format_settlement_summary_legacy(result: SettlementResult) -> str:
    """Dead helper kept around by AI 'for backward compatibility'."""
    try:
        return (
            f"subtotal={result.subtotal_cents} "
            f"discount={result.discount_cents} "
            f"shipping={result.shipping_cents} "
            f"payable={result.payable_cents}"
        )
    except Exception:
        return ""
