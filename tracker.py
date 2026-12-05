"""
Uniswap V2 USDC/WETH pool tracker (read-only).

Every few seconds it reads the pool's reserves, works out the price, quotes a
swap with my own math, checks that quote against Uniswap's Router, and saves
each reading to a CSV file.

Example:
    python tracker.py --readings 5 --interval 15 --trade 10 --chart
"""

import argparse
import csv
import os
import sys
import time
from datetime import datetime, timezone

import chain
from pool_math import (USDC_DECIMALS, WETH_DECIMALS, get_amount_out, implied_price,
                       price_impact_percent, to_human, to_raw)

DEFAULT_RPC = "https://ethereum-rpc.publicnode.com"

CSV_COLUMNS = ["observed_utc", "block", "usdc_reserve", "weth_reserve", "price_usdc_per_weth",
               "trade_weth", "my_quote_usdc", "router_quote_usdc", "quotes_match",
               "price_impact_percent"]


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Track the Uniswap V2 USDC/WETH pool.")
    parser.add_argument("--readings", type=int, default=5, help="how many readings to take")
    parser.add_argument("--interval", type=float, default=15, help="seconds between readings")
    parser.add_argument("--trade", type=float, default=10, help="WETH amount to quote a swap for")
    parser.add_argument("--out", default="readings.csv", help="CSV file to save readings to")
    parser.add_argument("--chart", action="store_true", help="save a price chart as price_chart.png")
    args = parser.parse_args(argv)
    validate_args(args)
    return args


def validate_args(args):
    """Give a clear error instead of crashing later on bad input."""
    if args.readings < 1:
        raise ValueError("--readings must be at least 1")
    if args.interval < 0:
        raise ValueError("--interval can't be negative")
    if args.trade <= 0:
        raise ValueError("--trade must be greater than 0")


def take_reading(w3, pair, router, trade_weth):
    """One reading: everything is read at the same block so the numbers match each other."""
    # Use one block behind the newest one. Public RPCs spread requests over many
    # nodes, and a node that's a moment behind might not have the newest block yet.
    block = w3.eth.block_number - 1
    chain.check_pair_tokens(pair, block)
    reserve_usdc, reserve_weth, _ = chain.read_reserves(pair, block)

    trade_raw = to_raw(trade_weth, WETH_DECIMALS)
    my_quote = get_amount_out(trade_raw, reserve_weth, reserve_usdc)
    router_quote = chain.router_quote_weth_to_usdc(router, trade_raw, block)

    return {
        "observed_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        "block": block,
        "usdc_reserve": round(to_human(reserve_usdc, USDC_DECIMALS), 2),
        "weth_reserve": round(to_human(reserve_weth, WETH_DECIMALS), 4),
        "price_usdc_per_weth": round(implied_price(reserve_usdc, reserve_weth), 2),
        "trade_weth": trade_weth,
        "my_quote_usdc": round(to_human(my_quote, USDC_DECIMALS), 2),
        "router_quote_usdc": round(to_human(router_quote, USDC_DECIMALS), 2),
        "quotes_match": my_quote == router_quote,
        "price_impact_percent": round(price_impact_percent(trade_raw, reserve_weth, reserve_usdc), 3),
    }


def save_chart(rows, path="price_chart.png"):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    blocks = [r["block"] for r in rows]
    prices = [r["price_usdc_per_weth"] for r in rows]
    plt.figure(figsize=(8, 4))
    plt.plot(blocks, prices, marker="o")
    plt.title("Uniswap V2 USDC/WETH implied price")
    plt.xlabel("Block number")
    plt.ylabel("USDC per WETH")
    plt.ticklabel_format(useOffset=False, style="plain", axis="x")
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(path)
    print(f"Saved chart to {path}")


def main(argv=None):
    try:
        args = parse_args(argv)
    except ValueError as e:
        print(f"Error: {e}")
        return 1

    rpc_url = os.environ.get("RPC_URL", DEFAULT_RPC)
    try:
        w3 = chain.connect(rpc_url)
        pair, router = chain.get_contracts(w3)
    except Exception as e:
        print(f"Error: {e}")
        return 1

    print(f"Connected to Ethereum mainnet via {rpc_url}")
    print(f"Pool: {chain.PAIR_ADDRESS}  |  quoting a swap of {args.trade} WETH -> USDC\n")
    print(f"{'block':>10} {'price (USDC/WETH)':>18} {'my quote':>14} {'router quote':>14} "
          f"{'match':>6} {'impact %':>9}")

    rows = []
    with open(args.out, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for i in range(args.readings):
            try:
                row = take_reading(w3, pair, router, args.trade)
            except Exception as e:
                print(f"Error on reading {i + 1}: {e}")
                return 1
            rows.append(row)
            writer.writerow(row)
            print(f"{row['block']:>10} {row['price_usdc_per_weth']:>18,.2f} "
                  f"{row['my_quote_usdc']:>14,.2f} {row['router_quote_usdc']:>14,.2f} "
                  f"{str(row['quotes_match']):>6} {row['price_impact_percent']:>9.3f}")
            if not row["quotes_match"]:
                print("  WARNING: my quote and the Router's quote don't match!")
            if i < args.readings - 1:
                time.sleep(args.interval)

    print(f"\nSaved {len(rows)} readings to {args.out}")
    if args.chart:
        save_chart(rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
