"""
Order placement orchestration layer.

Sits between the CLI and the raw BinanceFuturesClient:
  - calls validators before touching the API
  - formats and prints human-readable summaries
  - maps raw API responses into a clean OrderResult dataclass
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Optional

from .client import BinanceFuturesClient, BinanceAPIError, NetworkError
from .logging_config import get_logger
from .validators import (
    validate_order_type,
    validate_price,
    validate_quantity,
    validate_side,
    validate_stop_price,
    validate_symbol,
)

logger = get_logger("orders")


# ── Output colour helpers (no external deps) ──────────────────────────────────

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


def _c(text: str, colour: str) -> str:
    return f"{colour}{text}{RESET}"


# ── Result dataclass ──────────────────────────────────────────────────────────

@dataclass
class OrderResult:
    success: bool
    order_id: Optional[int] = None
    symbol: Optional[str] = None
    side: Optional[str] = None
    order_type: Optional[str] = None
    status: Optional[str] = None
    orig_qty: Optional[str] = None
    executed_qty: Optional[str] = None
    avg_price: Optional[str] = None
    price: Optional[str] = None
    raw: dict = field(default_factory=dict)
    error: Optional[str] = None

    @classmethod
    def from_response(cls, data: dict) -> "OrderResult":
        return cls(
            success=True,
            order_id=data.get("orderId"),
            symbol=data.get("symbol"),
            side=data.get("side"),
            order_type=data.get("type"),
            status=data.get("status"),
            orig_qty=data.get("origQty"),
            executed_qty=data.get("executedQty"),
            avg_price=data.get("avgPrice"),
            price=data.get("price"),
            raw=data,
        )

    @classmethod
    def from_error(cls, error: str) -> "OrderResult":
        return cls(success=False, error=error)


# ── Printer ───────────────────────────────────────────────────────────────────

def _divider(char: str = "─", width: int = 56) -> str:
    return char * width


def print_request_summary(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: Optional[str],
    stop_price: Optional[str],
) -> None:
    print()
    print(_c(_divider("═"), CYAN))
    print(_c("  ORDER REQUEST", BOLD))
    print(_c(_divider(), CYAN))
    print(f"  {'Symbol':<14}: {_c(symbol, BOLD)}")
    print(f"  {'Side':<14}: {_c(side, GREEN if side == 'BUY' else RED)}")
    print(f"  {'Type':<14}: {order_type}")
    print(f"  {'Quantity':<14}: {quantity}")
    if price:
        print(f"  {'Limit Price':<14}: {price}")
    if stop_price:
        print(f"  {'Stop Price':<14}: {stop_price}")
    print(_c(_divider("═"), CYAN))
    print()


def print_order_result(result: OrderResult) -> None:
    if not result.success:
        print()
        print(_c(_divider("═"), RED))
        print(_c("  ✗  ORDER FAILED", BOLD))
        print(_c(_divider(), RED))
        print(f"  {result.error}")
        print(_c(_divider("═"), RED))
        print()
        return

    status_colour = GREEN if result.status in ("FILLED", "NEW") else YELLOW
    print(_c(_divider("═"), GREEN))
    print(_c("  ✓  ORDER PLACED SUCCESSFULLY", BOLD))
    print(_c(_divider(), GREEN))
    print(f"  {'Order ID':<16}: {_c(str(result.order_id), BOLD)}")
    print(f"  {'Symbol':<16}: {result.symbol}")
    print(f"  {'Side':<16}: {_c(result.side, GREEN if result.side == 'BUY' else RED)}")
    print(f"  {'Type':<16}: {result.order_type}")
    print(f"  {'Status':<16}: {_c(result.status, status_colour)}")
    print(f"  {'Original Qty':<16}: {result.orig_qty}")
    print(f"  {'Executed Qty':<16}: {result.executed_qty}")
    if result.avg_price and float(result.avg_price) > 0:
        print(f"  {'Avg Price':<16}: {result.avg_price}")
    if result.price and float(result.price) > 0:
        print(f"  {'Limit Price':<16}: {result.price}")
    print(_c(_divider("═"), GREEN))
    print()


# ── Main order function ───────────────────────────────────────────────────────

def place_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: Optional[str] = None,
    stop_price: Optional[str] = None,
    time_in_force: str = "GTC",
    dry_run: bool = False,
) -> OrderResult:
    """
    Validate inputs, optionally dry-run, then place an order via the client.

    Returns an OrderResult regardless of success or failure.
    """
    # ── Validate ────────────────────────────────────────────────────────────
    try:
        symbol = validate_symbol(symbol)
        side = validate_side(side)
        order_type = validate_order_type(order_type)
        quantity = validate_quantity(quantity)
        price = validate_price(price, order_type)
        stop_price = validate_stop_price(stop_price, order_type)
    except ValueError as exc:
        logger.error("Validation error: %s", exc)
        return OrderResult.from_error(f"Validation error: {exc}")

    # ── Print request summary ────────────────────────────────────────────────
    print_request_summary(symbol, side, order_type, quantity, price, stop_price)

    if dry_run:
        logger.info("Dry-run mode — order not sent to exchange.")
        print(_c("  DRY RUN — no order was sent to the exchange.", YELLOW))
        print()
        return OrderResult(success=True, symbol=symbol, side=side, order_type=order_type,
                           orig_qty=quantity, status="DRY_RUN")

    # ── Place order ──────────────────────────────────────────────────────────
    try:
        data = client.place_order(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
            time_in_force=time_in_force,
        )
    except BinanceAPIError as exc:
        logger.error("API error placing order: %s", exc)
        return OrderResult.from_error(f"API error [{exc.code}]: {exc.message}")
    except NetworkError as exc:
        logger.error("Network error placing order: %s", exc)
        return OrderResult.from_error(f"Network error: {exc}")
    except Exception as exc:
        logger.exception("Unexpected error placing order")
        return OrderResult.from_error(f"Unexpected error: {exc}")

    result = OrderResult.from_response(data)
    print_order_result(result)
    logger.debug("Full response: %s", json.dumps(data, indent=2))
    return result
