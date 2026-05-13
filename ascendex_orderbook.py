#!/usr/bin/env python3
"""
Fetch and display the order book for a trading pair on AscendEX exchange.

Usage:
    python ascendex_orderbook.py <BASE> <QUOTE> [--depth N] [-t SECONDS]

Example:
    python ascendex_orderbook.py BTC USDT
    python ascendex_orderbook.py ETH USDT --depth 20 -t 5
"""

import argparse
import os
import sys
import time
from datetime import datetime

import requests

ASCENDEX_BASE_URL = "https://ascendex.com"
DEPTH_ENDPOINT = "/api/pro/v1/depth"
PRODUCTS_ENDPOINT = "/api/pro/v1/products"
TICKER_ENDPOINT = "/api/pro/v1/ticker"

# ANSI colors
RED = "\033[91m"
GREEN = "\033[92m"
CYAN = "\033[96m"
YELLOW = "\033[93m"
BOLD = "\033[1m"
DIM = "\033[2m"
RESET = "\033[0m"

def supports_color() -> bool:
    return sys.stdout.isatty() and os.environ.get("TERM") != "dumb"

USE_COLOR = supports_color()

def c(text: str, color: str) -> str:
    return f"{color}{text}{RESET}" if USE_COLOR else text

def clear_screen() -> None:
    if USE_COLOR:
        sys.stdout.write("\033[2J\033[H")
        sys.stdout.flush()
    else:
        os.system("cls" if os.name == "nt" else "clear")

def validate_symbol(symbol: str) -> bool:
    try:
        resp = requests.get(
            f"{ASCENDEX_BASE_URL}{PRODUCTS_ENDPOINT}",
            timeout=10,
        )
        if resp.status_code != 200:
            return False
        data = resp.json()
        products = data.get("data", [])
        return any(p.get("symbol") == symbol for p in products)
    except requests.RequestException:
        return False

def fetch_order_book(symbol: str) -> dict:
    resp = requests.get(
        f"{ASCENDEX_BASE_URL}{DEPTH_ENDPOINT}",
        params={"symbol": symbol},
        timeout=10,
    )
    resp.raise_for_status()
    payload = resp.json()
    # AscendEX wraps the book in data.data
    inner = payload.get("data", {})
    book = inner.get("data", {}) if isinstance(inner, dict) else {}
    return book

def fetch_ticker(symbol: str) -> dict:
    try:
        resp = requests.get(
            f"{ASCENDEX_BASE_URL}{TICKER_ENDPOINT}",
            params={"symbol": symbol},
            timeout=10,
        )
        resp.raise_for_status()
        payload = resp.json()
        return payload.get("data", {}) or {}
    except requests.RequestException:
        return {}

def format_number(value: float, decimals: int = 8) -> str:
    formatted = f"{value:,.{decimals}f}"
    if "." in formatted:
        formatted = formatted.rstrip("0").rstrip(".")
    return formatted

def print_order_book(
    base: str,
    quote: str,
    symbol: str,
    book: dict,
    ticker: dict,
    depth: int,
    refresh: int,
) -> None:
    bids = [(float(p), float(q)) for p, q in book.get("bids", [])]
    asks = [(float(p), float(q)) for p, q in book.get("asks", [])]

    bids.sort(key=lambda x: x[0], reverse=True)
    asks.sort(key=lambda x: x[0])

    bids = bids[:depth]
    asks = asks[:depth]

    best_bid = bids[0][0] if bids else 0.0
    best_ask = asks[0][0] if asks else 0.0
    spread = best_ask - best_bid if best_bid and best_ask else 0.0
    mid = (best_bid + best_ask) / 2 if best_bid and best_ask else 0.0
    spread_pct = (spread / mid * 100) if mid else 0.0

    total_bid_qty = sum(q for _, q in bids)
    total_ask_qty = sum(q for _, q in asks)
    total_bid_value = sum(p * q for p, q in bids)
    total_ask_value = sum(p * q for p, q in asks)

    width = 104
    title = f"AscendEX Order Book — {base}/{quote}  (symbol: {symbol})"
    stamp = f"Fetched at {datetime.utcnow().isoformat(timespec='seconds')}Z"
    if refresh > 0:
        stamp += f"  •  refresh every {refresh}s  •  Ctrl+C to exit"

    print(c("=" * width, CYAN))
    print(c(title.center(width), BOLD))
    print(c(stamp.center(width), DIM))
    print(c("=" * width, CYAN))

    if ticker:
        # AscendEX ticker fields
        close = ticker.get("close")
        open_ = ticker.get("open")
        high = ticker.get("high")
        low = ticker.get("low")
        vol = ticker.get("volume")  # base volume
        last = float(close) if close is not None else 0.0
        open_p = float(open_) if open_ is not None else 0.0
        high_p = float(high) if high is not None else 0.0
        low_p = float(low) if low is not None else 0.0
        vol_p = float(vol) if vol is not None else 0.0
        change_pct = ((last - open_p) / open_p * 100) if open_p else 0.0
        quote_vol = vol_p * last if last else 0.0
        change_color = GREEN if change_pct >= 0 else RED

        print("\n" + c("24h Ticker Stats:", BOLD))
        print(f"  Last Price : {format_number(last)} {quote}")
        print(f"  24h Change : {c(f'{change_pct:+.2f}%', change_color)}")
        print(f"  24h High   : {format_number(high_p)} {quote}")
        print(f"  24h Low    : {format_number(low_p)} {quote}")
        print(f"  24h Volume : {format_number(vol_p, 4)} {base}")
        print(f"  24h Quote  : {format_number(quote_vol, 2)} {quote}  (approx)")

    print("\n" + c("Market Snapshot:", BOLD))
    print(f"  Best Bid   : {c(format_number(best_bid), GREEN)} {quote}")
    print(f"  Best Ask   : {c(format_number(best_ask), RED)} {quote}")
    print(f"  Mid Price  : {format_number(mid)} {quote}")
    print(f"  Spread     : {format_number(spread)} {quote}  ({spread_pct:.4f}%)")

    col_w = (width - 3) // 2

    bid_header = f"BIDS (buyers) — top {len(bids)}"
    ask_header = f"ASKS (sellers) — top {len(asks)}"

    print("\n" + c("-" * width, CYAN))
    print(
        c(bid_header.center(col_w), BOLD + GREEN)
        + c(" | ", CYAN)
        + c(ask_header.center(col_w), BOLD + RED)
    )
    print(c("-" * width, CYAN))

    price_lbl = f"Price ({quote})"
    qty_lbl = f"Qty ({base})"
    total_lbl = f"Total ({quote})"
    sub = f"{'#':>3}  {price_lbl:>16}  {qty_lbl:>14}  {total_lbl:>16}"
    print(c(sub.center(col_w), DIM) + c(" | ", CYAN) + c(sub.center(col_w), DIM))
    print(c("-" * width, CYAN))

    rows = max(len(bids), len(asks))
    for i in range(rows):
        if i < len(bids):
            price, qty = bids[i]
            notional = price * qty
            bid_cell = (
                f"{i+1:>3}  "
                f"{c(f'{format_number(price):>16}', GREEN)}  "
                f"{format_number(qty, 6):>14}  "
                f"{format_number(notional, 4):>16}"
            )
            visible_len = len(
                f"{i+1:>3}  {format_number(price):>16}  "
                f"{format_number(qty, 6):>14}  {format_number(notional, 4):>16}"
            )
            bid_cell += " " * max(0, col_w - visible_len)
        else:
            bid_cell = " " * col_w

        if i < len(asks):
            price, qty = asks[i]
            notional = price * qty
            ask_cell = (
                f"{i+1:>3}  "
                f"{c(f'{format_number(price):>16}', RED)}  "
                f"{format_number(qty, 6):>14}  "
                f"{format_number(notional, 4):>16}"
            )
            visible_len = len(
                f"{i+1:>3}  {format_number(price):>16}  "
                f"{format_number(qty, 6):>14}  {format_number(notional, 4):>16}"
            )
            ask_cell += " " * max(0, col_w - visible_len)
        else:
            ask_cell = " " * col_w

        print(f"{bid_cell}{c(' | ', CYAN)}{ask_cell}")

    print(c("-" * width, CYAN))

    bid_totals = (
        f"  Totals: qty={format_number(total_bid_qty, 6)} {base}  "
        f"value={format_number(total_bid_value, 4)} {quote}"
    )
    ask_totals = (
        f"  Totals: qty={format_number(total_ask_qty, 6)} {base}  "
        f"value={format_number(total_ask_value, 4)} {quote}"
    )
    print(
        c(bid_totals.ljust(col_w), GREEN)
        + c(" | ", CYAN)
        + c(ask_totals.ljust(col_w), RED)
    )

    print("\n" + c("Order Book Imbalance:", BOLD))
    total_qty = total_bid_qty + total_ask_qty
    if total_qty > 0:
        bid_pct = total_bid_qty / total_qty * 100
        ask_pct = total_ask_qty / total_qty * 100
        if bid_pct > ask_pct:
            skew = c("BUY pressure", GREEN)
        else:
            skew = c("SELL pressure", RED)
        bar_len = 60
        bid_bar = int(round(bid_pct / 100 * bar_len))
        ask_bar = bar_len - bid_bar
        bar = c("█" * bid_bar, GREEN) + c("█" * ask_bar, RED)
        print(f"  Bid share  : {c(f'{bid_pct:.2f}%', GREEN)}")
        print(f"  Ask share  : {c(f'{ask_pct:.2f}%', RED)}")
        print(f"  Skew       : {skew}")
        print(f"  [{bar}]")

    print("\n" + c("=" * width, CYAN))

def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fetch the AscendEX order book for a trading pair."
    )
    parser.add_argument("base", help="Base coin ticker, e.g. BTC")
    parser.add_argument("quote", help="Quote coin ticker, e.g. USDT")
    parser.add_argument(
        "--depth",
        type=int,
        default=20,
        help="Number of levels to display per side "
             "(default: 20; AscendEX returns up to ~50)",
    )
    parser.add_argument(
        "-t",
        "--refresh",
        type=int,
        default=0,
        help="Auto-refresh interval in seconds (0 = no refresh, default: 0)",
    )
    args = parser.parse_args()

    base = args.base.upper().strip()
    quote = args.quote.upper().strip()
    symbol = f"{base}/{quote}"
    depth = max(1, min(args.depth, 100))
    refresh = max(0, args.refresh)

    print(f"Validating symbol {symbol} on AscendEX...")
    if not validate_symbol(symbol):
        inverse = f"{quote}/{base}"
        if validate_symbol(inverse):
            print(
                f"Error: '{symbol}' not found, but '{inverse}' exists. "
                f"Did you swap base and quote?",
                file=sys.stderr,
            )
        else:
            print(
                f"Error: trading pair '{symbol}' is not listed on AscendEX.",
                file=sys.stderr,
            )
        return 1

    def render_once() -> None:
        book = fetch_order_book(symbol)
        ticker = fetch_ticker(symbol)
        if refresh > 0:
            clear_screen()
        print_order_book(base, quote, symbol, book, ticker, depth, refresh)

    try:
        if refresh == 0:
            render_once()
        else:
            while True:
                try:
                    render_once()
                except requests.RequestException as exc:
                    print(
                        c(f"\n[warn] fetch failed: {exc} — retrying in {refresh}s",
                          YELLOW),
                        file=sys.stderr,
                    )
                time.sleep(refresh)
    except KeyboardInterrupt:
        print("\nExiting.")
        return 0
    except requests.RequestException as exc:
        print(f"Error fetching data from AscendEX: {exc}", file=sys.stderr)
        return 2

    return 0

if __name__ == "__main__":
    sys.exit(main())