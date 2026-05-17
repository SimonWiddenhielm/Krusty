from __future__ import annotations
import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), ".env"))


@dataclass
class Config:
    anthropic_api_key: str = field(
        default_factory=lambda: os.environ["ANTHROPIC_API_KEY"]
    )
    news_api_key: str | None = field(
        default_factory=lambda: os.environ.get("NEWS_API_KEY") or None
    )
    model: str = "claude-sonnet-4-6"
    max_news_items: int = 10
    min_option_volume: int = 50
    max_expiry_days: int = 60
    paper_trading_file: str = field(
        default_factory=lambda: os.path.join(
            os.path.dirname(__file__), "paper_trades.json"
        )
    )
    rss_feeds: list[str] = field(
        default_factory=lambda: [
            "https://www.cnbc.com/id/100003114/device/rss/rss.html",
            "https://www.cnbc.com/id/15839135/device/rss/rss.html",  # CNBC Markets
            "https://feeds.a.dj.com/rss/RSSMarketsMain.xml",          # WSJ Markets
            "https://feeds.a.dj.com/rss/RSSWSJD.xml",                 # WSJ
            "https://rss.nytimes.com/services/xml/rss/nyt/Business.xml",
        ]
    )


CONFIG = Config()
