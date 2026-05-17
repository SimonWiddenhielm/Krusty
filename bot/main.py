#!/usr/bin/env python3
from __future__ import annotations
import argparse
import sys

from models import Recommendation
from portfolio import PaperPortfolio
from recommender import run_analysis


def print_recommendations(recs: list[Recommendation]) -> None:
    width = 70
    print("\n" + "=" * width)
    print(" OPTIONS TRADE RECOMMENDATIONS ".center(width))
    print("=" * width)

    if not recs:
        print("\n  No compelling trades identified from current news.")
        print("=" * width + "\n")
        return

    for i, rec in enumerate(recs, 1):
        conf = rec.confidence.upper()
        print(
            f"\n[{i}] {rec.ticker} — {rec.action} {rec.option_type.upper()}"
            f" @ ${rec.strike} exp {rec.expiry}  [confidence: {conf}]"
        )
        print(f"    Max Loss: {rec.max_loss_estimate}")
        words = rec.reasoning.split()
        line = "    Reasoning: "
        for word in words:
            if len(line) + len(word) + 1 > width:
                print(line)
                line = "               " + word + " "
            else:
                line += word + " "
        if line.strip():
            print(line)
        if rec.source_headlines:
            print("    Sources:", ", ".join(f'"{h}"' for h in rec.source_headlines[:2]))

    print("\n" + "=" * width + "\n")


def prompt_paper_positions(recs: list[Recommendation], portfolio: PaperPortfolio) -> None:
    if not recs:
        return
    print("\nWould you like to record any of these as paper trades? (enter number or 'n')")
    for i, rec in enumerate(recs, 1):
        answer = input(f"  [{i}] {rec.ticker} {rec.action} {rec.option_type} ${rec.strike}? [y/n]: ").strip().lower()
        if answer == "y":
            qty_str = input("    Quantity (contracts, default 1): ").strip()
            qty = int(qty_str) if qty_str.isdigit() else 1
            price_str = input("    Entry price (premium per share, e.g. 1.50): ").strip()
            try:
                price = float(price_str)
            except ValueError:
                price = 0.0
            pos = portfolio.open_position(rec, quantity=qty, entry_price=price)
            print(f"    Opened position {pos.id}")


def print_positions(portfolio: PaperPortfolio) -> None:
    positions = portfolio.list_positions()
    if not positions:
        print("No paper positions recorded.")
        return
    print(f"\n{'ID':<10} {'Ticker':<8} {'Type':<6} {'Strike':<8} {'Expiry':<12} {'Qty':<5} {'Entry':<8} {'Status'}")
    print("-" * 70)
    for p in positions:
        print(
            f"{p.id:<10} {p.ticker:<8} {p.option_type:<6} {p.strike:<8.2f}"
            f" {p.expiry:<12} {p.quantity:<5} {p.entry_price:<8.2f} {p.status}"
        )
    print()


def print_pnl(portfolio: PaperPortfolio) -> None:
    print("Fetching live prices for open positions...")
    summary = portfolio.get_pnl_summary()
    print(f"\n--- Paper Trading P&L Summary ---")
    print(f"  Open positions:    {summary['open_positions']}")
    print(f"  Closed positions:  {summary['closed_positions']}")
    print(f"  Total invested:    ${summary['total_invested']:.2f}")
    print(f"  Realized P&L:      ${summary['realized_pnl']:.2f}")
    print(f"  Unrealized P&L:    ${summary['unrealized_pnl']:.2f}")
    total = summary["realized_pnl"] + summary["unrealized_pnl"]
    print(f"  Total P&L:         ${total:.2f}")
    print()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="News-driven options trading bot powered by Claude AI"
    )
    parser.add_argument(
        "--tickers",
        nargs="+",
        metavar="TICKER",
        help="Skip news fetching; analyze these tickers directly",
    )
    parser.add_argument(
        "--paper",
        action="store_true",
        help="After analysis, prompt to record recommendations as paper trades",
    )
    parser.add_argument(
        "--positions",
        action="store_true",
        help="List all paper trading positions",
    )
    parser.add_argument(
        "--pnl",
        action="store_true",
        help="Show paper trading P&L summary (fetches live prices)",
    )
    parser.add_argument(
        "--open-position",
        nargs=3,
        metavar=("REC_INDEX", "QTY", "PRICE"),
        help="Open a paper position: --open-position 1 2 1.50",
    )
    parser.add_argument(
        "--close-position",
        nargs=2,
        metavar=("POS_ID", "EXIT_PRICE"),
        help="Close a paper position: --close-position abc12345 2.75",
    )

    args = parser.parse_args()
    portfolio = PaperPortfolio()

    if args.positions:
        print_positions(portfolio)
        return

    if args.pnl:
        print_pnl(portfolio)
        return

    if args.close_position:
        pos_id, exit_price_str = args.close_position
        try:
            exit_price = float(exit_price_str)
        except ValueError:
            print("Exit price must be a number.")
            sys.exit(1)
        pos = portfolio.close_position(pos_id, exit_price)
        if pos:
            pnl = (pos.exit_price - pos.entry_price) * pos.quantity * 100
            print(f"Closed position {pos.id}. P&L: ${pnl:.2f}")
        else:
            print(f"No open position found with ID {pos_id}.")
        return

    recs = run_analysis(tickers=args.tickers)
    print_recommendations(recs)

    if args.open_position:
        idx_str, qty_str, price_str = args.open_position
        try:
            idx = int(idx_str) - 1
            qty = int(qty_str)
            price = float(price_str)
        except ValueError:
            print("Invalid --open-position arguments.")
            sys.exit(1)
        if 0 <= idx < len(recs):
            pos = portfolio.open_position(recs[idx], quantity=qty, entry_price=price)
            print(f"Opened paper position {pos.id} for {pos.ticker} {pos.option_type} ${pos.strike}")
        else:
            print(f"Recommendation index {idx + 1} out of range.")
        return

    if args.paper:
        prompt_paper_positions(recs, portfolio)


if __name__ == "__main__":
    main()
