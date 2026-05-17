import time
import aiohttp
from datetime import date
from config import API_FOOTBALL_KEY, API_FOOTBALL_BASE, CACHE_TTL_FIXTURES, CACHE_TTL_LIVE, CACHE_TTL_ODDS


class Cache:
    def __init__(self):
        self._store: dict[str, tuple[float, object]] = {}

    def get(self, key: str):
        entry = self._store.get(key)
        if entry and time.monotonic() < entry[0]:
            return entry[1]
        return None

    def set(self, key: str, value, ttl: int):
        self._store[key] = (time.monotonic() + ttl, value)


_cache = Cache()


def _headers() -> dict:
    return {
        "x-rapidapi-key": API_FOOTBALL_KEY,
        "x-rapidapi-host": "v3.football.api-sports.io",
    }


async def _get(session: aiohttp.ClientSession, path: str, params: dict) -> dict:
    async with session.get(f"{API_FOOTBALL_BASE}{path}", params=params, headers=_headers()) as resp:
        resp.raise_for_status()
        return await resp.json()


async def get_fixtures_today(session: aiohttp.ClientSession, leagues: list[int]) -> list[dict]:
    today = date.today().isoformat()
    results = []
    for league_id in leagues:
        cache_key = f"fixtures:{today}:{league_id}"
        cached = _cache.get(cache_key)
        if cached is not None:
            results.extend(cached)
            continue
        data = await _get(session, "/fixtures", {"date": today, "league": league_id, "season": date.today().year})
        fixtures = data.get("response", [])
        _cache.set(cache_key, fixtures, CACHE_TTL_FIXTURES)
        results.extend(fixtures)
    return results


async def get_live_fixtures(session: aiohttp.ClientSession, leagues: list[int]) -> list[dict]:
    league_str = "-".join(str(lid) for lid in leagues)
    cache_key = f"live:{league_str}"
    cached = _cache.get(cache_key)
    if cached is not None:
        return cached
    data = await _get(session, "/fixtures", {"live": league_str})
    fixtures = data.get("response", [])
    _cache.set(cache_key, fixtures, CACHE_TTL_LIVE)
    return fixtures


async def get_odds(session: aiohttp.ClientSession, fixture_id: int) -> list[dict]:
    cache_key = f"odds:{fixture_id}"
    cached = _cache.get(cache_key)
    if cached is not None:
        return cached
    data = await _get(session, "/odds", {"fixture": fixture_id, "bookmaker": 8})  # 8 = Bet365
    odds = data.get("response", [])
    _cache.set(cache_key, odds, CACHE_TTL_ODDS)
    return odds


async def get_fixture_stats(session: aiohttp.ClientSession, fixture_id: int) -> list[dict]:
    data = await _get(session, "/fixtures/statistics", {"fixture": fixture_id})
    return data.get("response", [])
