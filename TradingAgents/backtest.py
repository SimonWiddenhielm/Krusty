"""CLI entry point for backtesting TradingAgents.

Single ticker:
    python backtest.py --ticker NVDA --start 2024-01-01 --end 2024-06-30

Multi-ticker portfolio (equal-weight, $100k capital):
    python backtest.py --tickers NVDA AAPL MSFT --start 2024-01-01 --end 2024-06-30

Common options:
    --holding-days 5          Days to hold before measuring return
    --freq 10                 Analyse every N-th trading day
    --analysts market news    Analyst subset (fewer = faster/cheaper)
    --capital 50000           Starting capital for portfolio mode
    --allow-short             Also act on Sell/Underweight signals

LLM provider (Claude example):
    --provider anthropic \\
    --deep-model claude-sonnet-4-6 \\
    --quick-model claude-haiku-4-5-20251001
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from dotenv import load_dotenv
load_dotenv()

from tradingagents.backtesting import Backtester, PortfolioBacktester


def main():
    parser = argparse.ArgumentParser(
        description="Backtest TradingAgents — single ticker or multi-ticker portfolio",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )

    # Ticker selection — one of --ticker or --tickers required
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--ticker",  metavar="TICKER",           help="Single ticker, e.g. NVDA")
    group.add_argument("--tickers", nargs="+", metavar="TICKER",help="Multiple tickers for portfolio mode")

    parser.add_argument("--start",         required=True,               help="Start date YYYY-MM-DD")
    parser.add_argument("--end",           required=True,               help="End date YYYY-MM-DD")
    parser.add_argument("--holding-days",  type=int,   default=5,       help="Days to hold each position (default: 5)")
    parser.add_argument("--freq",          type=int,   default=10,      help="Analyse every N-th trading day (default: 10)")
    parser.add_argument("--analysts",      nargs="+",
                        default=["market", "news"],
                        choices=["market", "social", "news", "fundamentals"],
                        help="Analysts to use (default: market news)")
    parser.add_argument("--capital",       type=float, default=100_000, help="Starting capital in USD — portfolio mode only (default: 100000)")
    parser.add_argument("--allow-short",   action="store_true",         help="Act on Sell/Underweight signals with short positions")
    parser.add_argument("--provider",      default=None,                help="LLM provider: openai | anthropic | google")
    parser.add_argument("--deep-model",    default=None,                help="Model for deep thinking agents")
    parser.add_argument("--quick-model",   default=None,                help="Model for quick thinking agents")

    args = parser.parse_args()

    config_overrides = {}
    if args.provider:
        config_overrides["llm_provider"] = args.provider
    if args.deep_model:
        config_overrides["deep_think_llm"] = args.deep_model
    if args.quick_model:
        config_overrides["quick_think_llm"] = args.quick_model

    if args.ticker:
        bt = Backtester(
            ticker=args.ticker.upper(),
            start_date=args.start,
            end_date=args.end,
            holding_days=args.holding_days,
            freq=args.freq,
            analysts=args.analysts,
            config=config_overrides,
        )
        results = bt.run()
        bt.print_summary(results)
    else:
        pb = PortfolioBacktester(
            tickers=args.tickers,
            start_date=args.start,
            end_date=args.end,
            initial_capital=args.capital,
            holding_days=args.holding_days,
            freq=args.freq,
            analysts=args.analysts,
            allow_short=args.allow_short,
            config=config_overrides,
        )
        results = pb.run()
        pb.print_summary(results)


if __name__ == "__main__":
    main()
