"""CLI entry point for backtesting TradingAgents.

Examples:
    # Basic backtest — NVDA, H1 2024, hold 5 days, analyse every 10 trading days
    python backtest.py --ticker NVDA --start 2024-01-01 --end 2024-06-30

    # Custom holding period and analysis frequency
    python backtest.py --ticker AAPL --start 2023-06-01 --end 2024-01-01 \\
        --holding-days 3 --freq 5

    # Use only fast/cheap analysts (market + news only)
    python backtest.py --ticker TSLA --start 2024-01-01 --end 2024-12-31 \\
        --analysts market news

    # Use all four analysts (slower but more thorough)
    python backtest.py --ticker MSFT --start 2024-01-01 --end 2024-06-30 \\
        --analysts market social news fundamentals

    # Use Claude instead of the default OpenAI
    python backtest.py --ticker NVDA --start 2024-01-01 --end 2024-06-30 \\
        --provider anthropic --deep-model claude-sonnet-4-6 --quick-model claude-haiku-4-5-20251001
"""

import argparse
import os
import sys

# Make sure we can import tradingagents from this directory
sys.path.insert(0, os.path.dirname(__file__))

from dotenv import load_dotenv
load_dotenv()

from tradingagents.backtesting import Backtester


def main():
    parser = argparse.ArgumentParser(
        description="Backtest TradingAgents multi-agent system over a date range",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--ticker",        required=True,               help="Stock ticker, e.g. NVDA")
    parser.add_argument("--start",         required=True,               help="Start date YYYY-MM-DD")
    parser.add_argument("--end",           required=True,               help="End date YYYY-MM-DD")
    parser.add_argument("--holding-days",  type=int,   default=5,       help="Days to hold before measuring return (default: 5)")
    parser.add_argument("--freq",          type=int,   default=10,      help="Analyse every N-th trading day (default: 10)")
    parser.add_argument("--analysts",      nargs="+",
                        default=["market", "news"],
                        choices=["market", "social", "news", "fundamentals"],
                        help="Analysts to use (default: market news)")
    parser.add_argument("--provider",      default=None,                help="LLM provider: openai | anthropic | google (default: from .env or openai)")
    parser.add_argument("--deep-model",    default=None,                help="Model for deep thinking (default: from config)")
    parser.add_argument("--quick-model",   default=None,                help="Model for quick thinking (default: from config)")

    args = parser.parse_args()

    config_overrides = {}
    if args.provider:
        config_overrides["llm_provider"] = args.provider
    if args.deep_model:
        config_overrides["deep_think_llm"] = args.deep_model
    if args.quick_model:
        config_overrides["quick_think_llm"] = args.quick_model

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


if __name__ == "__main__":
    main()
