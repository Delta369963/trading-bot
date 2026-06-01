# Binance Futures Trading Bot (USDT-M)

A robust command-line trading bot written in Python to place Market, Limit, and Stop-Market orders on the Binance Futures Testnet (USDT-M). This project uses direct REST API communication and features advanced client-side input validation, clock-drift synchronization, and dual (console + file) structured logging.

## Features

- **Direct REST API Calls**: Employs Python's `requests` library directly, removing bulky external SDK dependencies.
- **Request Signing & Time Synchronization**: Cryptographically signs private payloads with HMAC-SHA256. It automatically synchronizes the local clock with the Binance Futures server time to resolve potential `-1021 INVALID_TIMESTAMP` exceptions.
- **Exchange Filter Validations**: Validates orders client-side against the exchange rules:
  - Lot size and minimum/maximum quantities (`LOT_SIZE`).
  - Tick size adjustments for price bounds (`PRICE_FILTER`).
  - Estimated notional value check (`MIN_NOTIONAL` e.g., $50 USDT minimum for BTCUSDT) to catch potential rejections before reaching the exchange.
- **Double Logging Layout**: Log entries are output concurrently to the console (clean, high-level info) and written to `trading_bot.log` (deep API request query parameters, header details, and raw JSON responses).
- **Interactive UI Wizard (Bonus)**: Launches a guided step-by-step wizard if run with no options or with `-i` / `--interactive`.
- **Extra Order Type (Bonus)**: Supports `STOP_MARKET` order types.

---

## Project Structure

```
trading_bot/
│
├── bot/
│   ├── __init__.py
│   ├── client.py          # Binance Futures REST Client & signature engine
│   ├── orders.py          # Order orchestrator and validation runner
│   ├── validators.py      # Basic and live exchange filter validator functions
│   └── logging_config.py  # Logger setup for stdout & log file
│
├── cli.py                 # CLI/Wizard Entry Point
├── requirements.txt       # Dependencies list
└── README.md              # Project documentation
```

---

## Installation & Setup

1. **Clone or Extract** the project directory:
   ```bash
   cd trading_bot
   ```

2. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure API Credentials**:
   Register a Binance Futures Testnet account (login via GitHub) at [Binance Futures Testnet](https://testnet.binancefuture.com) and click **Generate API Key**.
   
   Create a `.env` file in the root of the project:
   ```env
   BINANCE_API_KEY=your_testnet_api_key_here
   BINANCE_API_SECRET=your_testnet_api_secret_here
   ```
   *(Alternatively, you can input credentials when running in Interactive Mode, or specify them via CLI parameters.)*

---

## How to Run

The bot supports both CLI mode (with arguments) and Interactive Mode.

### 1. Interactive Wizard Mode (Recommended)

To run the interactive wizard, execute the script without arguments or with the `-i` flag:
```bash
python cli.py
```
This guides you through selecting the symbol, side, order type, quantity, price, and confirming order execution. It will also offer to save your API keys if not already configured in `.env`.

### 2. CLI Mode Examples

Run with `-h` or `--help` to inspect all options:
```bash
python cli.py --help
```

#### Place a MARKET Order
```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

#### Place a LIMIT Order
```bash
python cli.py --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.001 --price 60000
```

#### Place a STOP_MARKET Order (Bonus)
```bash
python cli.py -s BTCUSDT -d SELL -t STOP_MARKET -q 0.001 -sp 58000
```

---

## Assumptions & Design Choices

1. **Testnet-Only Operations**: Designed to safely point to `https://testnet.binancefuture.com` and use USDT-M Futures.
2. **Order Constraints**: Default `timeInForce` for LIMIT orders is set to `GTC` (Good 'Til Cancelled).
3. **Notional Value Check**: When placing MARKET or STOP_MARKET orders, the bot fetches the current ticker price to estimate and validate the notional value (`quantity * current_price`) against the symbol's `MIN_NOTIONAL` filter (e.g. 50 USDT).
4. **Log Storage**: Log files are generated at `trading_bot.log` in the same directory as the executable script.
