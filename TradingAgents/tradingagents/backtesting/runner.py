"""Simple backtesting harness for TradingAgentsGraph.

Loops propagate() over a date range, records BUY/SELL/HOLD decisions,
fetches realized returns via yfinance, and prints a summary table.

Usage:
    from tradingagents.backtesting import Backtester
    bt = Backtester("NVDA", "2024-01-01", "2024-06-30", holding_days=5, freq=10)
    results = bt.run()
    bt.print_summary(results)
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

import yfinance as yf


# Ratings that map to a long position
_BULLISH = {"buy", "overweight"}
# Ratings that map to a short position
_BEARISH = {"sell", "underweight"}


def _get_trading_dates(ticker: str, start: str, end: str, freq: int) -> list[str]:
    """Return every freq-th trading day for ticker between start and end."""
    hist = yf.Ticker(ticker).history(start=start, end=end)
    if hist.empty:
        raise ValueError(f"No price data for {ticker} between {start} and {end}")
    dates = [d.strftime("%Y-%m-%d") for d in hist.index]
    return dates[::freq]


def _signal_to_direction(signal: str) -> int:
    """Return +1 (long), -1 (short), or 0 (no trade)."""
    s = signal.strip().lower()
    if s in _BULLISH:
        return 1
    if s in _BEARISH:
        return -1
    return 0


class Backtester:
    def __init__(
        self,
        ticker: str,
        start_date: str,
        end_date: str,
        holding_days: int = 5,
        freq: int = 10,
        analysts: list[str] | None = None,
        config: dict[str, Any] | None = None,
    ):
        """
        Args:
            ticker:       Stock ticker symbol, e.g. "NVDA"
            start_date:   ISO date string "YYYY-MM-DD"
            end_date:     ISO date string "YYYY-MM-DD"
            holding_days: How many trading days to hold before closing
            freq:         Analyse every freq-th trading day (10 = bi-weekly)
            analysts:     Subset of analysts to run — fewer = faster/cheaper
                          Options: "market", "social", "news", "fundamentals"
            config:       Optional config overrides passed to TradingAgentsGraph
        """
        self.ticker = ticker
        self.start_date = start_date
        self.end_date = end_date
        self.holding_days = holding_days
        self.freq = freq
        self.analysts = analysts or ["market", "news"]
        self.config = config or {}

    def run(self) -> list[dict]:
        """Run the backtest and return a list of trade result dicts."""
        # Import here to avoid circular deps and slow startup on module load
        from tradingagents.graph.trading_graph import TradingAgentsGraph
        from tradingagents.default_config import DEFAULT_CONFIG

        config = {**DEFAULT_CONFIG, **self.config}

        print(f"\n{'='*60}")
        print(f"  Backtest: {self.ticker}  |  {self.start_date} → {self.end_date}")
        print(f"  Analysts: {self.analysts}  |  Hold: {self.holding_days}d  |  Freq: every {self.freq} trading days")
        print(f"{'='*60}\n")

        dates = _get_trading_dates(self.ticker, self.start_date, self.end_date, self.freq)
        print(f"  {len(dates)} analysis dates to run\n")

        ta = TradingAgentsGraph(
            selected_analysts=self.analysts,
            debug=False,
            config=config,
        )
        benchmark = ta._resolve_benchmark(self.ticker)

        results = []
        cumulative = 1.0

        for i, date in enumerate(dates, 1):
            print(f"[{i:>2}/{len(dates)}] {date} ...", end=" ", flush=True)

            try:
                _, signal = ta.propagate(self.ticker, date)
            except Exception as e:
                print(f"ERROR: {e}")
                continue

            direction = _signal_to_direction(signal)

            raw_return, alpha_return, actual_days = ta._fetch_returns(
                self.ticker, date, holding_days=self.holding_days, benchmark=benchmark
            )

            trade_return = None
            if raw_return is not None and direction != 0:
                trade_return = direction * raw_return
                cumulative *= (1 + trade_return)

            results.append({
                "date": date,
                "signal": signal,
                "direction": direction,
                "raw_return": raw_return,
                "alpha_return": alpha_return,
                "trade_return": trade_return,
                "cumulative": cumulative if trade_return is not None else None,
                "holding_days": actual_days,
                "benchmark": benchmark,
            })

            ret_str = f"{trade_return*100:+.1f}%" if trade_return is not None else "n/a"
            print(f"{signal:<12} → {ret_str}  (cumulative: {(cumulative-1)*100:+.1f}%)")

            # Small pause to avoid hammering yfinance / the LLM API
            if i < len(dates):
                time.sleep(1)

        return results

    def print_summary(self, results: list[dict]) -> None:
        """Print a summary table and key performance metrics."""
        if not results:
            print("No results to summarise.")
            return

        trades = [r for r in results if r["trade_return"] is not None]
        wins   = [r for r in trades if r["trade_return"] > 0]
        losses = [r for r in trades if r["trade_return"] < 0]

        total_return = (results[-1]["cumulative"] - 1) * 100 if results[-1]["cumulative"] else 0
        avg_return   = sum(r["trade_return"] for r in trades) / len(trades) * 100 if trades else 0
        win_rate     = len(wins) / len(trades) * 100 if trades else 0

        all_alphas = [r["alpha_return"] for r in trades if r["alpha_return"] is not None]
        avg_alpha  = sum(all_alphas) / len(all_alphas) * 100 if all_alphas else 0

        returns = [r["trade_return"] for r in trades]
        if len(returns) > 1:
            import statistics
            avg_r = sum(returns) / len(returns)
            std_r = statistics.stdev(returns)
            sharpe = (avg_r / std_r) * (252 / self.holding_days) ** 0.5 if std_r else 0
        else:
            sharpe = 0

        # Signal distribution
        from collections import Counter
        signal_counts = Counter(r["signal"] for r in results)

        width = 62
        print(f"\n{'='*width}")
        print(f"  BACKTEST RESULTS — {self.ticker}  ({self.start_date} → {self.end_date})".center(width))
        print(f"{'='*width}")

        # Per-trade table
        print(f"\n  {'Date':<12} {'Signal':<14} {'Return':>8} {'Alpha':>8} {'Cumul.':>8}")
        print(f"  {'-'*12} {'-'*14} {'-'*8} {'-'*8} {'-'*8}")
        for r in results:
            ret = f"{r['trade_return']*100:+.1f}%" if r["trade_return"] is not None else "  skip"
            alp = f"{r['alpha_return']*100:+.1f}%" if r["alpha_return"] is not None else "   n/a"
            cum = f"{(r['cumulative']-1)*100:+.1f}%" if r["cumulative"] is not None else "     —"
            print(f"  {r['date']:<12} {r['signal']:<14} {ret:>8} {alp:>8} {cum:>8}")

        # Summary stats
        print(f"\n  {'─'*width}")
        print(f"  Trades executed : {len(trades)} / {len(results)} analysis dates")
        print(f"  Win rate        : {win_rate:.0f}%  ({len(wins)}W / {len(losses)}L)")
        print(f"  Avg trade return: {avg_return:+.2f}%")
        print(f"  Avg alpha       : {avg_alpha:+.2f}% vs {results[0]['benchmark'] if results else 'SPY'}")
        print(f"  Total return    : {total_return:+.2f}%")
        print(f"  Sharpe (annl.)  : {sharpe:.2f}")

        print(f"\n  Signal distribution:")
        for sig, count in sorted(signal_counts.items(), key=lambda x: -x[1]):
            bar = "█" * count
            print(f"    {sig:<14} {bar} {count}")

        print(f"{'='*width}\n")
