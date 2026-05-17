from __future__ import annotations
import sys
import xml.etree.ElementTree as ET
import requests

from config import CONFIG
from models import NewsItem


def fetch_rss_news() -> list[NewsItem]:
    items: list[NewsItem] = []
    seen_urls: set[str] = set()
    headers = {"User-Agent": "Mozilla/5.0 (compatible; news-bot/1.0)"}

    for feed_url in CONFIG.rss_feeds:
        try:
            resp = requests.get(feed_url, timeout=8, headers=headers)
            resp.raise_for_status()
            root = ET.fromstring(resp.content)

            ns = {"atom": "http://www.w3.org/2005/Atom"}
            channel = root.find("channel")
            entries = channel.findall("item") if channel is not None else root.findall(".//atom:entry", ns)
            source_title = (
                (channel.findtext("title") or feed_url) if channel is not None else feed_url
            )

            for entry in entries[:5]:
                atom_link = entry.find("atom:link", ns)
                atom_href = atom_link.get("href", "") if atom_link is not None else ""
                url = entry.findtext("link") or atom_href or ""
                if not url or url in seen_urls:
                    continue
                seen_urls.add(url)
                title = (entry.findtext("title") or "").strip()
                summary = (entry.findtext("description") or entry.findtext("atom:summary", ns) or "")[:500].strip()
                pub = entry.findtext("pubDate") or entry.findtext("atom:published", ns) or ""
                items.append(
                    NewsItem(
                        title=title,
                        summary=summary,
                        source=source_title,
                        url=url,
                        published_at=pub,
                    )
                )
        except Exception as e:
            print(f"[news] RSS feed {feed_url} failed: {e}", file=sys.stderr)

    return items[: CONFIG.max_news_items]


def fetch_newsapi_news(query: str = "stock market options earnings") -> list[NewsItem]:
    url = "https://newsapi.org/v2/everything"
    params = {
        "q": query,
        "language": "en",
        "sortBy": "publishedAt",
        "pageSize": CONFIG.max_news_items,
        "apiKey": CONFIG.news_api_key,
    }
    resp = requests.get(url, params=params, timeout=10)
    resp.raise_for_status()
    data = resp.json()

    items = []
    for article in data.get("articles", []):
        items.append(
            NewsItem(
                title=article.get("title", "").strip(),
                summary=(article.get("description") or "")[:500].strip(),
                source=article.get("source", {}).get("name", ""),
                url=article.get("url", ""),
                published_at=article.get("publishedAt", ""),
            )
        )
    return items


def get_financial_news() -> list[NewsItem]:
    if CONFIG.news_api_key:
        try:
            return fetch_newsapi_news()
        except Exception as e:
            print(f"[news] NewsAPI failed ({e}), falling back to RSS", file=sys.stderr)
    return fetch_rss_news()
