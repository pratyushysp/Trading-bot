"""
Binance Futures Testnet REST client.

Handles:
  - HMAC-SHA256 request signing
  - Server time sync to avoid timestamp errors
  - Structured logging of every request/response/error
  - Typed exceptions for clean error propagation
"""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import requests

from .logging_config import get_logger

logger = get_logger("client")

BASE_URL = "https://testnet.binancefuture.com"
RECV_WINDOW = 5000  # milliseconds


class BinanceAPIError(Exception):
    """Raised when Binance returns a non-2xx response or error JSON."""

    def __init__(self, code: int, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"Binance API error {code}: {message}")


class NetworkError(Exception):
    """Raised on connection / timeout failures."""


class BinanceFuturesClient:
    """
    Thin wrapper around the Binance Futures USDT-M REST API (Testnet).

    Parameters
    ----------
    api_key : str
        Your Binance Futures Testnet API key.
    api_secret : str
        Your Binance Futures Testnet API secret.
    timeout : int
        Request timeout in seconds (default 10).
    """

    def __init__(self, api_key: str, api_secret: str, timeout: int = 10) -> None:
        self._api_key = api_key
        self._api_secret = api_secret.encode()
        self._timeout = timeout
        self._session = requests.Session()
        self._session.headers.update(
            {
                "X-MBX-APIKEY": self._api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            }
        )
        logger.debug("BinanceFuturesClient initialised (base_url=%s)", BASE_URL)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _server_time_ms(self) -> int:
        """Fetch server time to avoid clock-skew errors."""
        try:
            resp = self._session.get(
                f"{BASE_URL}/fapi/v1/time", timeout=self._timeout
            )
            resp.raise_for_status()
            return int(resp.json()["serverTime"])
        except Exception as exc:
            logger.warning("Could not fetch server time (%s), using local time.", exc)
            return int(time.time() * 1000)

    def _sign(self, params: Dict[str, Any]) -> str:
        query = urlencode(params)
        return hmac.new(self._api_secret, query.encode(), hashlib.sha256).hexdigest()

    def _signed_params(self, params: Dict[str, Any]) -> Dict[str, Any]:
        params["timestamp"] = self._server_time_ms()
        params["recvWindow"] = RECV_WINDOW
        params["signature"] = self._sign(params)
        return params

    def _handle_response(self, response: requests.Response) -> Dict[str, Any]:
        try:
            data = response.json()
        except ValueError:
            data = {}

        logger.debug("HTTP %s | url=%s | body=%s", response.status_code, response.url, data)

        if not response.ok:
            code = data.get("code", response.status_code)
            msg = data.get("msg", response.text)
            logger.error("API error | code=%s | msg=%s", code, msg)
            raise BinanceAPIError(code, msg)

        return data

    # ------------------------------------------------------------------
    # Public API methods
    # ------------------------------------------------------------------

    def get_account(self) -> Dict[str, Any]:
        """Return futures account details (balance, positions, etc.)."""
        params = self._signed_params({})
        logger.debug("GET /fapi/v2/account params=%s", {k: v for k, v in params.items() if k != "signature"})
        try:
            resp = self._session.get(
                f"{BASE_URL}/fapi/v2/account", params=params, timeout=self._timeout
            )
        except requests.RequestException as exc:
            logger.error("Network error on get_account: %s", exc)
            raise NetworkError(str(exc)) from exc
        return self._handle_response(resp)

    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: str,
        price: Optional[str] = None,
        stop_price: Optional[str] = None,
        time_in_force: str = "GTC",
    ) -> Dict[str, Any]:
        """
        Place a new futures order.

        Parameters
        ----------
        symbol        : Trading pair, e.g. "BTCUSDT"
        side          : "BUY" or "SELL"
        order_type    : "MARKET", "LIMIT", or "STOP_MARKET"
        quantity      : Order size as a string
        price         : Limit price (required for LIMIT)
        stop_price    : Trigger price (required for STOP_MARKET)
        time_in_force : "GTC" (default), "IOC", or "FOK"
        """
        params: Dict[str, Any] = {
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "quantity": quantity,
        }

        if order_type == "LIMIT":
            params["price"] = price
            params["timeInForce"] = time_in_force

        if order_type == "STOP_MARKET":
            params["stopPrice"] = stop_price

        # Log the request summary (no secret)
        logger.info(
            "Placing order | symbol=%s side=%s type=%s qty=%s price=%s stopPrice=%s",
            symbol, side, order_type, quantity, price, stop_price,
        )

        signed = self._signed_params(params)
        try:
            resp = self._session.post(
                f"{BASE_URL}/fapi/v1/order", data=signed, timeout=self._timeout
            )
        except requests.RequestException as exc:
            logger.error("Network error on place_order: %s", exc)
            raise NetworkError(str(exc)) from exc

        result = self._handle_response(resp)
        logger.info("Order placed | orderId=%s status=%s", result.get("orderId"), result.get("status"))
        return result

    def cancel_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Cancel an open order by orderId."""
        params = self._signed_params({"symbol": symbol, "orderId": order_id})
        logger.info("Cancelling order | symbol=%s orderId=%s", symbol, order_id)
        try:
            resp = self._session.delete(
                f"{BASE_URL}/fapi/v1/order", params=params, timeout=self._timeout
            )
        except requests.RequestException as exc:
            logger.error("Network error on cancel_order: %s", exc)
            raise NetworkError(str(exc)) from exc
        return self._handle_response(resp)

    def get_open_orders(self, symbol: Optional[str] = None) -> list:
        """Return all open orders, optionally filtered by symbol."""
        params: Dict[str, Any] = {}
        if symbol:
            params["symbol"] = symbol
        params = self._signed_params(params)
        try:
            resp = self._session.get(
                f"{BASE_URL}/fapi/v1/openOrders", params=params, timeout=self._timeout
            )
        except requests.RequestException as exc:
            logger.error("Network error on get_open_orders: %s", exc)
            raise NetworkError(str(exc)) from exc
        return self._handle_response(resp)  # type: ignore[return-value]

    def get_position(self, symbol: Optional[str] = None) -> list:
        """Return current futures positions."""
        params: Dict[str, Any] = {}
        if symbol:
            params["symbol"] = symbol
        params = self._signed_params(params)
        try:
            resp = self._session.get(
                f"{BASE_URL}/fapi/v2/positionRisk", params=params, timeout=self._timeout
            )
        except requests.RequestException as exc:
            logger.error("Network error on get_position: %s", exc)
            raise NetworkError(str(exc)) from exc
        result = self._handle_response(resp)
        # Return only positions with non-zero size unless fetching all
        if symbol:
            return result  # type: ignore[return-value]
        return [p for p in result if float(p.get("positionAmt", 0)) != 0]  # type: ignore[return-value]
