"""
Input validation for trading bot CLI arguments.
All validators raise ValueError with a human-readable message on failure.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional


VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET"}


def validate_symbol(symbol: str) -> str:
    """Return uppercased symbol, or raise ValueError."""
    if not symbol or not symbol.strip():
        raise ValueError("Symbol cannot be empty.")
    s = symbol.strip().upper()
    if not s.isalnum():
        raise ValueError(f"Symbol '{s}' must be alphanumeric (e.g. BTCUSDT).")
    return s


def validate_side(side: str) -> str:
    """Return uppercased side (BUY/SELL), or raise ValueError."""
    s = side.strip().upper()
    if s not in VALID_SIDES:
        raise ValueError(f"Side must be one of {sorted(VALID_SIDES)}, got '{side}'.")
    return s


def validate_order_type(order_type: str) -> str:
    """Return uppercased order type, or raise ValueError."""
    t = order_type.strip().upper()
    if t not in VALID_ORDER_TYPES:
        raise ValueError(
            f"Order type must be one of {sorted(VALID_ORDER_TYPES)}, got '{order_type}'."
        )
    return t


def validate_quantity(quantity: str | float) -> str:
    """Return quantity as a string with up to 3 decimal places, or raise ValueError."""
    try:
        qty = Decimal(str(quantity))
    except InvalidOperation:
        raise ValueError(f"Quantity '{quantity}' is not a valid number.")
    if qty <= 0:
        raise ValueError(f"Quantity must be positive, got {qty}.")
    # Binance accepts up to 3 decimal places for most futures pairs
    return format(qty.quantize(Decimal("0.001")), 'f')


def validate_price(price: Optional[str | float], order_type: str) -> Optional[str]:
    """
    Validate and return price as string, or raise ValueError.
    Price is required for LIMIT and STOP_MARKET orders.
    """
    if order_type in ("MARKET", "STOP_MARKET"):
        # No limit price for these types
        return None

    if price is None or str(price).strip() == "":
        raise ValueError(f"Price is required for {order_type} orders.")

    try:
        p = Decimal(str(price))
    except InvalidOperation:
        raise ValueError(f"Price '{price}' is not a valid number.")
    if p <= 0:
        raise ValueError(f"Price must be positive, got {p}.")
    result = p.quantize(Decimal("0.01"))
    # Avoid scientific notation like 9E+4
    return format(result, 'f')


def validate_stop_price(stop_price: Optional[str | float], order_type: str) -> Optional[str]:
    """Stop price required for STOP_MARKET orders."""
    if order_type != "STOP_MARKET":
        return None
    if stop_price is None or str(stop_price).strip() == "":
        raise ValueError("Stop price (--stop-price) is required for STOP_MARKET orders.")
    try:
        p = Decimal(str(stop_price))
    except InvalidOperation:
        raise ValueError(f"Stop price '{stop_price}' is not a valid number.")
    if p <= 0:
        raise ValueError(f"Stop price must be positive, got {p}.")
    return format(p.quantize(Decimal("0.01")), 'f')
