from __future__ import annotations

from analyzer import analyze, extract_tickers
from models import Recommendation
from news import get_financial_news
from options import fetch_options_chain


def run_analysis(tickers: list[str] | None = None) -> list[Recommendation]:
    if tickers:
        print(f"[1/3] Using provided tickers: {', '.join(tickers)}")
        news = []
    else:
        print("[1/4] Fetching financial news...")
        news = get_financial_news()
        if not news:
            print("  No news fetched. Check your internet connection or feed URLs.")
            return []
        print(f"  Found {len(news)} news items.")

        print("[2/4] Identifying tickers from news...")
        tickers = extract_tickers(news)
        if not tickers:
            print("  No tickers identified in news. Try --tickers to specify manually.")
            return []
        print(f"  Identified: {', '.join(tickers)}")
        step_prefix = "[3/4]"

    step_prefix = "[2/3]" if tickers and not news else "[3/4]"
    print(f"{step_prefix} Fetching options chains...")
    chains = []
    for ticker in tickers[:8]:
        chain = fetch_options_chain(ticker)
        if chain:
            chains.append(chain)
            print(f"  {ticker}: spot=${chain.spot_price:.2f}, {len(chain.contracts)} contracts")
        else:
            print(f"  {ticker}: skipped (no data)")

    if not chains:
        print("  Could not fetch any options data.")
        return []

    final_step = "[3/3]" if (tickers and not news) else "[4/4]"
    print(f"{final_step} Running Claude analysis...")
    recommendations = analyze(news, chains)
    return recommendations
