from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class NewsItem:
    title: str
    summary: str
    source: str
    url: str
    published_at: str
    tickers: list[str] = field(default_factory=list)


@dataclass
class OptionContract:
    strike: float
    expiry: str
    option_type: str  # "call" | "put"
    last_price: float
    bid: float
    ask: float
    implied_volatility: float
    open_interest: int
    volume: int
    delta: float | None = None


@dataclass
class OptionsChain:
    ticker: str
    spot_price: float
    contracts: list[OptionContract]


@dataclass
class Recommendation:
    ticker: str
    option_type: str        # "call" | "put"
    strike: float
    expiry: str
    action: str             # "BUY" | "SELL" | "WATCH"
    confidence: str         # "high" | "medium" | "low"
    max_loss_estimate: str
    reasoning: str
    source_headlines: list[str]
    generated_at: str
    raw_claude_response: str = ""


@dataclass
class PaperPosition:
    id: str
    ticker: str
    option_type: str
    strike: float
    expiry: str
    quantity: int
    entry_price: float
    entry_date: str
    status: str             # "open" | "closed"
    exit_price: float | None = None
    exit_date: str | None = None
