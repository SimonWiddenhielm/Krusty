from __future__ import annotations
import math
import sys
from datetime import date, timedelta

import yfinance as yf

from config import CONFIG
from models import OptionContract, OptionsChain


def _safe_int(val, default: int = 0) -> int:
    try:
        f = float(val)
        return default if math.isnan(f) else int(f)
    except (TypeError, ValueError):
        return default


def _safe_float(val, default: float = 0.0) -> float:
    try:
        f = float(val)
        return default if math.isnan(f) else f
    except (TypeError, ValueError):
        return default


def fetch_options_chain(ticker: str) -> OptionsChain | None:
    try:
        stock = yf.Ticker(ticker)
        spot = _safe_float(stock.fast_info.last_price)
        if not spot:
            print(f"[options] No spot price for {ticker}", file=sys.stderr)
            return None

        today = date.today()
        cutoff = today + timedelta(days=CONFIG.max_expiry_days)

        valid_expiries = [
            exp
            for exp in (stock.options or [])
            if date.fromisoformat(exp) <= cutoff
        ]

        contracts: list[OptionContract] = []
        for expiry in valid_expiries[:4]:
            try:
                chain = stock.option_chain(expiry)
            except Exception as e:
                print(f"[options] {ticker} expiry {expiry} failed: {e}", file=sys.stderr)
                continue

            for df, opt_type in [(chain.calls, "call"), (chain.puts, "put")]:
                for _, row in df.iterrows():
                    volume = _safe_int(row.get("volume"))
                    if volume < CONFIG.min_option_volume:
                        continue
                    contracts.append(
                        OptionContract(
                            strike=_safe_float(row.get("strike")),
                            expiry=expiry,
                            option_type=opt_type,
                            last_price=_safe_float(row.get("lastPrice")),
                            bid=_safe_float(row.get("bid")),
                            ask=_safe_float(row.get("ask")),
                            implied_volatility=_safe_float(row.get("impliedVolatility")),
                            open_interest=_safe_int(row.get("openInterest")),
                            volume=volume,
                            delta=row.get("delta"),
                        )
                    )

        return OptionsChain(ticker=ticker, spot_price=spot, contracts=contracts)

    except Exception as e:
        print(f"[options] Failed to fetch chain for {ticker}: {e}", file=sys.stderr)
        return None


def nearest_atm_contracts(chain: OptionsChain, n: int = 5) -> list[OptionContract]:
    """Return the n nearest-ATM calls and n nearest-ATM puts."""
    spot = chain.spot_price
    calls = sorted(
        [c for c in chain.contracts if c.option_type == "call"],
        key=lambda c: abs(c.strike - spot),
    )[:n]
    puts = sorted(
        [c for c in chain.contracts if c.option_type == "put"],
        key=lambda c: abs(c.strike - spot),
    )[:n]
    return calls + puts
