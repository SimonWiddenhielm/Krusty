"""Backtesting harness for TradingAgentsGraph.

Single-ticker:
    from tradingagents.backtesting import Backtester
    bt = Backtester("NVDA", "2024-01-01", "2024-06-30", holding_days=5, freq=10)
    results = bt.run()
    bt.print_summary(results)

Multi-ticker portfolio:
    from tradingagents.backtesting import PortfolioBacktester
    pb = PortfolioBacktester(
        ["NVDA", "AAPL", "MSFT"], "2024-01-01", "2024-06-30",
        initial_capital=100_000, holding_days=5, freq=10,
    )
    results = pb.run()
    pb.print_summary(results)
"""

from __future__ import annotations

import statistics
import time
from collections import Counter, defaultdict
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

            signal = None
            for attempt in range(4):
                try:
                    _, signal = ta.propagate(self.ticker, date)
                    break
                except Exception as e:
                    if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e):
                        wait = 60 * (2 ** attempt)
                        print(f"\n  Rate limited — waiting {wait}s ...", end=" ", flush=True)
                        time.sleep(wait)
                    else:
                        print(f"ERROR: {e}")
                        break
            if signal is None:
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
            avg_r = sum(returns) / len(returns)
            std_r = statistics.stdev(returns)
            sharpe = (avg_r / std_r) * (252 / self.holding_days) ** 0.5 if std_r else 0
        else:
            sharpe = 0

        # Signal distribution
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


# ---------------------------------------------------------------------------
# Multi-ticker portfolio backtester
# ---------------------------------------------------------------------------

def _buy_and_hold_return(ticker: str, start: str, end: str) -> float | None:
    """Return the total price return of holding ticker from start to end."""
    try:
        hist = yf.Ticker(ticker).history(start=start, end=end)
        if len(hist) < 2:
            return None
        return float((hist["Close"].iloc[-1] - hist["Close"].iloc[0]) / hist["Close"].iloc[0])
    except Exception:
        return None


def _max_drawdown(equity_curve: list[float]) -> float:
    """Return maximum drawdown as a positive fraction (e.g. 0.12 = 12%)."""
    peak = equity_curve[0]
    max_dd = 0.0
    for v in equity_curve:
        if v > peak:
            peak = v
        dd = (peak - v) / peak if peak else 0
        if dd > max_dd:
            max_dd = dd
    return max_dd


class PortfolioBacktester:
    def __init__(
        self,
        tickers: list[str],
        start_date: str,
        end_date: str,
        initial_capital: float = 100_000,
        holding_days: int = 5,
        freq: int = 10,
        analysts: list[str] | None = None,
        allow_short: bool = False,
        config: dict[str, Any] | None = None,
    ):
        """
        Args:
            tickers:          List of stock tickers, e.g. ["NVDA", "AAPL"]
            start_date:       ISO date "YYYY-MM-DD"
            end_date:         ISO date "YYYY-MM-DD"
            initial_capital:  Starting capital in USD (default $100,000)
            holding_days:     Days to hold each position
            freq:             Analyse every freq-th trading day per ticker
            analysts:         Analyst subset — fewer = faster/cheaper
            allow_short:      If True, act on SELL/Underweight signals too
            config:           Config overrides for TradingAgentsGraph
        """
        self.tickers = [t.upper() for t in tickers]
        self.start_date = start_date
        self.end_date = end_date
        self.initial_capital = initial_capital
        self.holding_days = holding_days
        self.freq = freq
        self.analysts = analysts or ["market", "news"]
        self.allow_short = allow_short
        self.config = config or {}

    def run(self) -> dict:
        """Run the portfolio backtest.

        Returns a dict with:
          per_ticker  – {ticker: list[trade_dict]}
          all_trades  – all trades sorted by date
          portfolio   – {value, total_return, sharpe, max_drawdown, bnh_return}
        """
        from tradingagents.graph.trading_graph import TradingAgentsGraph
        from tradingagents.default_config import DEFAULT_CONFIG

        config = {**DEFAULT_CONFIG, **self.config}
        allocation = self.initial_capital / len(self.tickers)

        width = 66
        print(f"\n{'='*width}")
        print(f"  Portfolio Backtest  |  {self.start_date} → {self.end_date}".center(width))
        print(f"  Tickers: {', '.join(self.tickers)}".center(width))
        print(
            f"  Capital: ${self.initial_capital:,.0f}  |  "
            f"${allocation:,.0f}/ticker  |  Hold: {self.holding_days}d  |  "
            f"Freq: {self.freq}".center(width)
        )
        print(f"{'='*width}\n")

        ta = TradingAgentsGraph(selected_analysts=self.analysts, debug=False, config=config)

        per_ticker: dict[str, list[dict]] = {}

        for ticker in self.tickers:
            print(f"\n── {ticker} {'─'*(width-5-len(ticker))}")
            benchmark = ta._resolve_benchmark(ticker)
            try:
                dates = _get_trading_dates(ticker, self.start_date, self.end_date, self.freq)
            except ValueError as e:
                print(f"  Skipping {ticker}: {e}")
                per_ticker[ticker] = []
                continue

            print(f"  {len(dates)} dates  |  allocation ${allocation:,.0f}  |  benchmark {benchmark}\n")
            ticker_results: list[dict] = []
            cumulative_ticker = 1.0

            for i, date in enumerate(dates, 1):
                print(f"  [{i:>2}/{len(dates)}] {date} ...", end=" ", flush=True)
                signal = None
                for attempt in range(4):
                    try:
                        _, signal = ta.propagate(ticker, date)
                        break
                    except Exception as e:
                        if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e):
                            wait = 60 * (2 ** attempt)
                            print(f"\n    Rate limited — waiting {wait}s ...", end=" ", flush=True)
                            time.sleep(wait)
                        else:
                            print(f"ERROR: {e}")
                            break
                if signal is None:
                    continue

                direction = _signal_to_direction(signal)
                if not self.allow_short and direction == -1:
                    direction = 0

                raw_return, alpha_return, actual_days = ta._fetch_returns(
                    ticker, date, holding_days=self.holding_days, benchmark=benchmark
                )

                trade_return = pnl = None
                if raw_return is not None and direction != 0:
                    trade_return = direction * raw_return
                    pnl = allocation * trade_return
                    cumulative_ticker *= (1 + trade_return)

                ticker_results.append({
                    "ticker": ticker,
                    "date": date,
                    "signal": signal,
                    "direction": direction,
                    "raw_return": raw_return,
                    "alpha_return": alpha_return,
                    "trade_return": trade_return,
                    "pnl": pnl,
                    "benchmark": benchmark,
                    "holding_days": actual_days,
                })

                ret_str = f"{trade_return*100:+.1f}%" if trade_return is not None else "skip"
                pnl_str = f"${pnl:+,.0f}" if pnl is not None else ""
                print(f"{signal:<12} → {ret_str}  {pnl_str}")

                if i < len(dates):
                    time.sleep(1)

            per_ticker[ticker] = ticker_results

        # ── Portfolio-level aggregation ──────────────────────────────────────
        all_trades = sorted(
            [t for trades in per_ticker.values() for t in trades if t["pnl"] is not None],
            key=lambda t: t["date"],
        )

        portfolio_value = self.initial_capital
        equity_curve = [portfolio_value]
        for trade in all_trades:
            portfolio_value += trade["pnl"]
            equity_curve.append(portfolio_value)

        total_return = (portfolio_value - self.initial_capital) / self.initial_capital
        all_trade_returns = [t["trade_return"] for t in all_trades if t["trade_return"] is not None]

        if len(all_trade_returns) > 1:
            avg_r = sum(all_trade_returns) / len(all_trade_returns)
            std_r = statistics.stdev(all_trade_returns)
            sharpe = (avg_r / std_r) * (252 / self.holding_days) ** 0.5 if std_r else 0.0
        else:
            sharpe = 0.0

        max_dd = _max_drawdown(equity_curve)

        # Buy-and-hold: equal-weight of each ticker over the full period
        bnh_returns = []
        for t in self.tickers:
            r = _buy_and_hold_return(t, self.start_date, self.end_date)
            if r is not None:
                bnh_returns.append(r)
        bnh_return = sum(bnh_returns) / len(bnh_returns) if bnh_returns else None

        return {
            "per_ticker": per_ticker,
            "all_trades": all_trades,
            "equity_curve": equity_curve,
            "portfolio": {
                "final_value": portfolio_value,
                "total_return": total_return,
                "sharpe": sharpe,
                "max_drawdown": max_dd,
                "bnh_return": bnh_return,
                "num_trades": len(all_trades),
            },
        }

    def print_summary(self, results: dict) -> None:
        """Print per-ticker breakdown and overall portfolio stats."""
        per_ticker = results["per_ticker"]
        portfolio  = results["portfolio"]
        width = 66

        # ── Per-ticker summary table ─────────────────────────────────────────
        print(f"\n{'='*width}")
        print("  PER-TICKER BREAKDOWN".center(width))
        print(f"{'='*width}")
        print(f"\n  {'Ticker':<8} {'Trades':>7} {'Win%':>6} {'Avg Ret':>9} {'Total Ret':>10} {'Avg Alpha':>10}")
        print(f"  {'─'*8} {'─'*7} {'─'*6} {'─'*9} {'─'*10} {'─'*10}")

        for ticker, ticker_results in per_ticker.items():
            trades = [r for r in ticker_results if r["trade_return"] is not None]
            if not trades:
                print(f"  {ticker:<8} {'—':>7}")
                continue
            wins = [r for r in trades if r["trade_return"] > 0]
            avg_ret = sum(r["trade_return"] for r in trades) / len(trades) * 100
            # Compound total return for this ticker's allocation
            cum = 1.0
            for r in trades:
                cum *= (1 + r["trade_return"])
            total_ret = (cum - 1) * 100
            alphas = [r["alpha_return"] for r in trades if r["alpha_return"] is not None]
            avg_alpha = sum(alphas) / len(alphas) * 100 if alphas else 0
            win_pct = len(wins) / len(trades) * 100
            print(
                f"  {ticker:<8} {len(trades):>7} {win_pct:>5.0f}%"
                f" {avg_ret:>+8.2f}% {total_ret:>+9.2f}% {avg_alpha:>+9.2f}%"
            )

        # ── Signal distribution across all tickers ───────────────────────────
        all_results = [r for rs in per_ticker.values() for r in rs]
        signal_counts = Counter(r["signal"] for r in all_results)
        print(f"\n  Signal mix across all tickers:")
        for sig, count in sorted(signal_counts.items(), key=lambda x: -x[1]):
            bar = "█" * count
            print(f"    {sig:<14} {bar} {count}")

        # ── Portfolio summary ─────────────────────────────────────────────────
        print(f"\n{'='*width}")
        print("  PORTFOLIO SUMMARY".center(width))
        print(f"{'='*width}")
        print(f"\n  Initial capital  : ${self.initial_capital:>12,.2f}")
        print(f"  Final value      : ${portfolio['final_value']:>12,.2f}")
        print(f"  Total return     : {portfolio['total_return']*100:>+11.2f}%")
        if portfolio["bnh_return"] is not None:
            bnh = portfolio["bnh_return"] * 100
            alpha = portfolio["total_return"] * 100 - bnh
            print(f"  Buy-and-hold     : {bnh:>+11.2f}%  (equal-weight)")
            print(f"  Alpha vs B&H     : {alpha:>+11.2f}%")
        print(f"  Sharpe (annl.)   : {portfolio['sharpe']:>12.2f}")
        print(f"  Max drawdown     : {portfolio['max_drawdown']*100:>11.2f}%")
        print(f"  Trades executed  : {portfolio['num_trades']:>12}")
        print(f"\n{'='*width}\n")
