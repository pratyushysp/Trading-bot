# Binance Futures Testnet Trading Bot

A clean, production-structured Python CLI for placing orders on the **Binance Futures USDT-M Testnet**.

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py
│   ├── client.py          # Binance REST client (signing, requests, error handling)
│   ├── orders.py          # Order orchestration + CLI output formatting
│   ├── validators.py      # Input validation (symbol, side, type, qty, price)
│   └── logging_config.py  # Rotating file + console logger
├── logs/
│   └── trading_bot.log    # Auto-created on first run
├── cli.py                 # CLI entry point (argparse sub-commands)
├── requirements.txt
└── README.md
```

---

## Setup

### 1. Get Testnet API Credentials

1. Visit [https://testnet.binancefuture.com](https://testnet.binancefuture.com)
2. Log in with your GitHub account
3. Go to **API Key** section → generate a key pair
4. Copy your **API Key** and **Secret Key**

### 2. Clone / unzip the project

```bash
cd trading_bot
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

Only `requests` is required — no third-party Binance SDK needed.

### 4. Set credentials (recommended)

```bash
# Linux / macOS
export BINANCE_TESTNET_API_KEY="your_api_key_here"
export BINANCE_TESTNET_API_SECRET="your_api_secret_here"

# Windows CMD
set BINANCE_TESTNET_API_KEY=your_api_key_here
set BINANCE_TESTNET_API_SECRET=your_api_secret_here

# Windows PowerShell
$env:BINANCE_TESTNET_API_KEY="your_api_key_here"
$env:BINANCE_TESTNET_API_SECRET="your_api_secret_here"
```

If env vars are not set, the CLI will prompt for them interactively at startup.

---

## How to Run

### Place a MARKET order

```bash
# BUY 0.001 BTC at market price
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --qty 0.001

# SELL 0.5 ETH at market price
python cli.py place --symbol ETHUSDT --side SELL --type MARKET --qty 0.5
```

### Place a LIMIT order

```bash
# SELL 0.001 BTC with a limit price of $90,000
python cli.py place --symbol BTCUSDT --side SELL --type LIMIT --qty 0.001 --price 90000

# BUY 0.1 ETH with limit at $2,500 (IOC time-in-force)
python cli.py place --symbol ETHUSDT --side BUY --type LIMIT --qty 0.1 --price 2500 --tif IOC
```

### Place a STOP_MARKET order (bonus order type)

```bash
# Trigger a SELL if BTCUSDT drops to $80,000
python cli.py place --symbol BTCUSDT --side SELL --type STOP_MARKET --qty 0.001 --stop-price 80000

# Trigger a BUY if ETHUSDT rises above $2,200
python cli.py place --symbol ETHUSDT --side BUY --type STOP_MARKET --qty 0.01 --stop-price 2200
```

### Dry run (validate without sending to exchange)

```bash
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --qty 0.001 --dry-run
```

### View account balance

```bash
python cli.py account
```

### View open positions

```bash
python cli.py positions
python cli.py positions --symbol BTCUSDT
```

### List open orders

```bash
python cli.py open-orders
python cli.py open-orders --symbol BTCUSDT
```

### Help

```bash
python cli.py --help
python cli.py place --help
```

---

## Sample Output

```
════════════════════════════════════════════════════════
  ORDER REQUEST
────────────────────────────────────────────────────────
  Symbol        : BTCUSDT
  Side          : BUY
  Type          : MARKET
  Quantity      : 0.001
════════════════════════════════════════════════════════

════════════════════════════════════════════════════════
  ✓  ORDER PLACED SUCCESSFULLY
────────────────────────────────────────────────────────
  Order ID        : 111111111
  Symbol          : BTCUSDT
  Side            : BUY
  Type            : MARKET
  Status          : FILLED
  Original Qty    : 0.001
  Executed Qty    : 0.001
  Avg Price       : 83450.20
════════════════════════════════════════════════════════
```

---

## Logging

All API requests, responses, and errors are logged to `logs/trading_bot.log`.

- **Console**: INFO level and above
- **File**: DEBUG level (full request/response bodies, HMAC params excluded)
- Rotating: max 5 MB per file, 3 backups kept

Sample log entry:
```
2026-04-21T05:45:24 | INFO     | trading_bot.client | Placing order | symbol=BTCUSDT side=BUY type=MARKET qty=0.001
2026-04-21T05:45:24 | DEBUG    | trading_bot.client | HTTP 200 | url=... | body={...full response JSON...}
2026-04-21T05:45:24 | INFO     | trading_bot.client | Order placed | orderId=111111111 status=FILLED
```

---

## Architecture

| Layer | File | Responsibility |
|---|---|---|
| CLI | `cli.py` | Argument parsing, credential loading, sub-command dispatch |
| Orders | `bot/orders.py` | Validation → API call → result formatting |
| Client | `bot/client.py` | HMAC signing, HTTP requests, error mapping |
| Validators | `bot/validators.py` | Input sanitisation, typed errors |
| Logging | `bot/logging_config.py` | One-time logger setup, rotating file handler |

---

## Error Handling

| Error type | Handled by |
|---|---|
| Invalid CLI input (bad symbol, missing price) | `validators.py` → friendly message |
| Binance API errors (e.g. -1121 Invalid symbol) | `BinanceAPIError` in `client.py` |
| Network / timeout failures | `NetworkError` in `client.py` |
| Unexpected runtime errors | catch-all in `orders.py` |

All errors are logged to file AND printed to the terminal with a clear `✗` prefix.

---

## Assumptions

- **Testnet only** — base URL is hardcoded to `https://testnet.binancefuture.com`. Change `BASE_URL` in `bot/client.py` for mainnet use.
- **USDT-M Futures** — all orders target the linear perpetual futures market.
- **Hedge mode not assumed** — the bot uses the default one-way position mode. If your account is in hedge mode, add a `positionSide` parameter to `place_order()`.
- **Quantity precision** — truncated to 3 decimal places. Binance rejects orders that exceed the symbol's `LOT_SIZE` filter; adjust the quantize value in `validators.py` if needed.
- **Price precision** — truncated to 2 decimal places (suitable for BTC/ETH). For low-price coins, adjust the quantize value accordingly.
- **No order book / WebSocket** — this is a REST-only order placement tool, not a live strategy engine.
