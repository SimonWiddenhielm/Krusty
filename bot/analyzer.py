from __future__ import annotations
import json
import re
import sys
from dataclasses import asdict
from datetime import date, datetime, timezone

import anthropic

from config import CONFIG
from models import NewsItem, OptionContract, OptionsChain, Recommendation
from options import nearest_atm_contracts

client = anthropic.Anthropic(api_key=CONFIG.anthropic_api_key)

_SYSTEM_PROMPT = """\
You are a professional options trader and financial analyst with expertise in:
- Interpreting financial news for market-moving implications
- Options strategy selection (calls, puts, spreads)
- Risk/reward assessment and position sizing
- Identifying catalyst-driven opportunities vs. noise

You respond ONLY with valid JSON. Never include explanatory prose outside the JSON structure.
Never recommend positions in illiquid options (open interest < 100).
Always account for the bid/ask spread in your analysis.
Today's date: {today}"""

_ANALYSIS_PROMPT = """\
Analyze the following financial news and available options chains.
Return ONLY a JSON array of trade recommendations.

## News Items
{news_block}

## Available Options Data
{options_block}

## Required Output Format
Return a JSON array. Each element must have exactly these fields:
{{
  "ticker": "AAPL",
  "option_type": "call",
  "strike": 185.0,
  "expiry": "2024-02-16",
  "action": "BUY",
  "confidence": "medium",
  "max_loss_estimate": "$150 (full premium at ask)",
  "reasoning": "3-5 sentence explanation linking specific news catalyst to this options play",
  "source_headlines": ["headline 1", "headline 2"]
}}

Rules:
- Only recommend options where you can directly connect a news catalyst to price movement
- Prefer options with at least 2 weeks to expiry
- confidence must be one of: high, medium, low
- action must be one of: BUY, SELL, WATCH
- If no compelling trade exists, return an empty array []
- Maximum 5 recommendations total"""


def extract_tickers(news_items: list[NewsItem]) -> list[str]:
    headlines = "\n".join(f"- {n.title}" for n in news_items)
    try:
        response = client.messages.create(
            model=CONFIG.model,
            max_tokens=200,
            messages=[
                {
                    "role": "user",
                    "content": (
                        "Extract all US stock ticker symbols mentioned or strongly implied "
                        "in these headlines.\nReturn ONLY a JSON array of uppercase ticker "
                        'strings, e.g. ["AAPL", "MSFT"].\nIf no tickers are identifiable, '
                        f"return [].\n\nHeadlines:\n{headlines}"
                    ),
                }
            ],
        )
        raw = response.content[0].text.strip()
        tickers = json.loads(raw)
        return [t for t in tickers if isinstance(t, str)]
    except Exception as e:
        print(f"[analyzer] Ticker extraction failed: {e}", file=sys.stderr)
        return []


def analyze(news_items: list[NewsItem], chains: list[OptionsChain]) -> list[Recommendation]:
    news_block = _format_news_block(news_items)
    options_block = _format_options_block(chains)
    today = date.today().isoformat()

    try:
        response = client.messages.create(
            model=CONFIG.model,
            max_tokens=2000,
            system=[
                {
                    "type": "text",
                    "text": _SYSTEM_PROMPT.format(today=today),
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            messages=[
                {
                    "role": "user",
                    "content": _ANALYSIS_PROMPT.format(
                        news_block=news_block,
                        options_block=options_block,
                    ),
                }
            ],
        )
        raw = response.content[0].text.strip()
    except Exception as e:
        print(f"[analyzer] Claude API call failed: {e}", file=sys.stderr)
        return []

    return _parse_recommendations(raw)


def _format_news_block(items: list[NewsItem]) -> str:
    parts = []
    for i, item in enumerate(items, 1):
        parts.append(
            f"{i}. [{item.source}] {item.title}\n   {item.summary}\n   URL: {item.url}"
        )
    return "\n\n".join(parts)


def _format_options_block(chains: list[OptionsChain]) -> str:
    parts = []
    for chain in chains:
        contracts = nearest_atm_contracts(chain, n=5)
        contract_data = [
            {
                "strike": c.strike,
                "expiry": c.expiry,
                "type": c.option_type,
                "bid": c.bid,
                "ask": c.ask,
                "iv": round(c.implied_volatility, 3),
                "oi": c.open_interest,
                "vol": c.volume,
            }
            for c in contracts
        ]
        parts.append(
            f"{chain.ticker} (spot: ${chain.spot_price:.2f})\n"
            + json.dumps(contract_data, indent=2)
        )
    return "\n\n".join(parts)


def _parse_recommendations(raw: str) -> list[Recommendation]:
    now = datetime.now(timezone.utc).isoformat()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        match = re.search(r"\[.*\]", raw, re.DOTALL)
        if not match:
            print(f"[analyzer] Could not parse JSON from response:\n{raw}", file=sys.stderr)
            return []
        try:
            data = json.loads(match.group())
        except json.JSONDecodeError:
            print(f"[analyzer] JSON parse failed after regex extraction", file=sys.stderr)
            return []

    if not isinstance(data, list):
        return []

    results = []
    for item in data:
        if not isinstance(item, dict):
            continue
        try:
            results.append(
                Recommendation(
                    ticker=str(item["ticker"]).upper(),
                    option_type=str(item["option_type"]).lower(),
                    strike=float(item["strike"]),
                    expiry=str(item["expiry"]),
                    action=str(item["action"]).upper(),
                    confidence=str(item["confidence"]).lower(),
                    max_loss_estimate=str(item["max_loss_estimate"]),
                    reasoning=str(item["reasoning"]),
                    source_headlines=list(item.get("source_headlines", [])),
                    generated_at=now,
                    raw_claude_response=raw,
                )
            )
        except (KeyError, TypeError, ValueError) as e:
            print(f"[analyzer] Skipping malformed recommendation: {e}", file=sys.stderr)

    return results
