#!/usr/bin/env python3
"""
Binance Futures Testnet Trading Bot — CLI entry point.

Usage examples:
  python cli.py place --symbol BTCUSDT --side BUY  --type MARKET --qty 0.001
  python cli.py place --symbol BTCUSDT --side SELL --type LIMIT  --qty 0.001 --price 80000
  python cli.py place --symbol ETHUSDT --side BUY  --type STOP_MARKET --qty 0.01 --stop-price 2000
  python cli.py account
  python cli.py positions
  python cli.py open-orders --symbol BTCUSDT
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Optional

# Allow running directly from repo root
sys.path.insert(0, str(Path(__file__).resolve().parent))

from bot.client import BinanceFuturesClient, BinanceAPIError, NetworkError
from bot.logging_config import get_logger, setup_logging
from bot.orders import place_order, print_order_result, _c, GREEN, RED, CYAN, BOLD, RESET, _divider

# ── Logging ────────────────────────────────────────────────────────────────────
setup_logging()
logger = get_logger("cli")


# ── Credential helpers ─────────────────────────────────────────────────────────

def _get_credentials() -> tuple[str, str]:
    """
    Read API key and secret from env vars or prompt the user.
    Env vars: BINANCE_TESTNET_API_KEY and BINANCE_TESTNET_API_SECRET
    """
    key = os.environ.get("BINANCE_TESTNET_API_KEY", "").strip()
    secret = os.environ.get("BINANCE_TESTNET_API_SECRET", "").strip()

    if not key:
        key = input("Enter Binance Testnet API Key   : ").strip()
    if not secret:
        secret = input("Enter Binance Testnet API Secret: ").strip()

    if not key or not secret:
        print(_c("✗  API key and secret are required.", RED))
        sys.exit(1)

    return key, secret


def _build_client() -> BinanceFuturesClient:
    key, secret = _get_credentials()
    return BinanceFuturesClient(api_key=key, api_secret=secret)


# ── Sub-command handlers ───────────────────────────────────────────────────────

def cmd_place(args: argparse.Namespace) -> None:
    """Handle the 'place' sub-command."""
    client = _build_client()
    place_order(
        client=client,
        symbol=args.symbol,
        side=args.side,
        order_type=args.type,
        quantity=args.qty,
        price=args.price,
        stop_price=args.stop_price,
        time_in_force=args.tif,
        dry_run=args.dry_run,
    )


def cmd_account(args: argparse.Namespace) -> None:
    """Print account balance and margin info."""
    client = _build_client()
    try:
        data = client.get_account()
    except (BinanceAPIError, NetworkError) as exc:
        print(_c(f"✗  {exc}", RED))
        sys.exit(1)

    print()
    print(_c(_divider("═"), CYAN))
    print(_c("  ACCOUNT SUMMARY", BOLD))
    print(_c(_divider(), CYAN))
    print(f"  {'Total Wallet Bal':<22}: {data.get('totalWalletBalance', 'N/A')} USDT")
    print(f"  {'Total Unrealised PnL':<22}: {data.get('totalUnrealizedProfit', 'N/A')} USDT")
    print(f"  {'Total Margin Bal':<22}: {data.get('totalMarginBalance', 'N/A')} USDT")
    print(f"  {'Available Balance':<22}: {data.get('availableBalance', 'N/A')} USDT")
    print(_c(_divider("═"), CYAN))
    print()


def cmd_positions(args: argparse.Namespace) -> None:
    """Print open positions."""
    client = _build_client()
    try:
        positions = client.get_position(symbol=getattr(args, "symbol", None))
    except (BinanceAPIError, NetworkError) as exc:
        print(_c(f"✗  {exc}", RED))
        sys.exit(1)

    if not positions:
        print(_c("  No open positions.", CYAN))
        return

    print()
    print(_c(_divider("═"), CYAN))
    print(_c("  OPEN POSITIONS", BOLD))
    print(_c(_divider(), CYAN))
    for p in positions:
        side_colour = GREEN if float(p.get("positionAmt", 0)) > 0 else RED
        print(
            f"  {p['symbol']:<12}  Amt: {_c(p['positionAmt'], side_colour):<20}"
            f"  Entry: {p.get('entryPrice','N/A'):<12}"
            f"  PnL: {p.get('unRealizedProfit','N/A')}"
        )
    print(_c(_divider("═"), CYAN))
    print()


def cmd_open_orders(args: argparse.Namespace) -> None:
    """List open orders."""
    client = _build_client()
    symbol: Optional[str] = getattr(args, "symbol", None)
    try:
        orders = client.get_open_orders(symbol=symbol)
    except (BinanceAPIError, NetworkError) as exc:
        print(_c(f"✗  {exc}", RED))
        sys.exit(1)

    if not orders:
        print(_c("  No open orders.", CYAN))
        return

    print()
    print(_c(_divider("═"), CYAN))
    print(_c("  OPEN ORDERS", BOLD))
    print(_c(_divider(), CYAN))
    for o in orders:
        side_colour = GREEN if o.get("side") == "BUY" else RED
        print(
            f"  ID:{o['orderId']:<12}  {o['symbol']:<12}"
            f"  {_c(o['side'], side_colour):<14}  {o['type']:<14}"
            f"  Qty:{o['origQty']}  Price:{o.get('price','N/A')}"
        )
    print(_c(_divider("═"), CYAN))
    print()


# ── Argument parser ────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Binance Futures Testnet Trading Bot",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Market buy
  python cli.py place --symbol BTCUSDT --side BUY --type MARKET --qty 0.001

  # Limit sell
  python cli.py place --symbol BTCUSDT --side SELL --type LIMIT --qty 0.001 --price 80000

  # Stop-Market buy (bonus order type)
  python cli.py place --symbol ETHUSDT --side BUY --type STOP_MARKET --qty 0.01 --stop-price 2200

  # Dry-run (validation + summary only, no API call)
  python cli.py place --symbol BTCUSDT --side BUY --type MARKET --qty 0.001 --dry-run

  # Account balance
  python cli.py account

  # Positions
  python cli.py positions

  # Open orders for a symbol
  python cli.py open-orders --symbol BTCUSDT
        """,
    )

    sub = parser.add_subparsers(dest="command", required=True)

    # ── place ──────────────────────────────────────────────────────────────
    p_place = sub.add_parser("place", help="Place a new order")
    p_place.add_argument("--symbol",     required=True,  help="Trading pair, e.g. BTCUSDT")
    p_place.add_argument("--side",       required=True,  choices=["BUY", "SELL"], help="Order side")
    p_place.add_argument("--type",       required=True,  choices=["MARKET", "LIMIT", "STOP_MARKET"],
                         dest="type", help="Order type")
    p_place.add_argument("--qty",        required=True,  help="Order quantity")
    p_place.add_argument("--price",      default=None,   help="Limit price (required for LIMIT)")
    p_place.add_argument("--stop-price", default=None,   dest="stop_price",
                         help="Trigger price (required for STOP_MARKET)")
    p_place.add_argument("--tif",        default="GTC",  choices=["GTC", "IOC", "FOK"],
                         help="Time-in-force for LIMIT orders (default: GTC)")
    p_place.add_argument("--dry-run",    action="store_true",
                         help="Validate and summarise without sending to exchange")
    p_place.set_defaults(func=cmd_place)

    # ── account ────────────────────────────────────────────────────────────
    p_acc = sub.add_parser("account", help="Show account balance")
    p_acc.set_defaults(func=cmd_account)

    # ── positions ──────────────────────────────────────────────────────────
    p_pos = sub.add_parser("positions", help="Show open positions")
    p_pos.add_argument("--symbol", default=None, help="Filter by symbol (optional)")
    p_pos.set_defaults(func=cmd_positions)

    # ── open-orders ────────────────────────────────────────────────────────
    p_oo = sub.add_parser("open-orders", help="List open orders")
    p_oo.add_argument("--symbol", default=None, help="Filter by symbol (optional)")
    p_oo.set_defaults(func=cmd_open_orders)

    return parser


# ── Entry point ────────────────────────────────────────────────────────────────

def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    logger.debug("CLI args: %s", vars(args))
    args.func(args)


if __name__ == "__main__":
    main()
