"""Price rules. A template may have a custom price; Google Play can only charge fixed tiers.

The app and the DB (`create_gift`) use the custom price. Play Billing charges the NEAREST tier until
more Play products are created. The admin picks that tier when saving (same function, mirrored in TypeScript).
"""
from typing import Iterable


def effective_price(row: dict) -> int:
    """Custom price if the admin set one (0 = a free template), else the price tier's price."""
    custom = row.get("custom_price_inr")
    return int(custom) if custom is not None else int(row["price_tiers"]["price_inr"])


def nearest_tier(price: int, tiers: Iterable[dict]) -> dict:
    """Tier with the closest price. A tie goes to the cheaper tier (we never charge more than the shown price)."""
    return min(tiers, key=lambda t: (abs(t["price_inr"] - price), t["price_inr"]))


def discounted_price(price: int, *, percent_off: int | None = None, amount_off: int | None = None) -> int:
    """The price after a voucher, before tier rounding. Never below 0."""
    if percent_off:
        return max(0, round(price * (100 - min(percent_off, 100)) / 100))
    if amount_off:
        return max(0, price - amount_off)
    return price


def offer_price(price: int, tiers: Iterable[dict], *, percent_off: int | None = None, amount_off: int | None = None) -> int | None:
    """What a voucher makes this video cost, or None when it saves nothing.

    Play can only charge a tier, so the price drops to the HIGHEST tier at or below the discounted price (the user never pays
    more than the voucher promised). No tier that low: the cheapest tier, if it is still below the normal price. 0 = free.
    """
    if price <= 0:
        return None
    target = discounted_price(price, percent_off=percent_off, amount_off=amount_off)
    if target <= 0:
        return 0
    prices = sorted({int(t["price_inr"]) for t in tiers if int(t["price_inr"]) > 0})
    under = [p for p in prices if p <= target]
    best = under[-1] if under else (prices[0] if prices else None)
    return best if best is not None and best < price else None
