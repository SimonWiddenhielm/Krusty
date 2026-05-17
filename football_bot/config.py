import os
from dotenv import load_dotenv

load_dotenv()

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "")
API_FOOTBALL_KEY = os.getenv("API_FOOTBALL_KEY", "")

# Channel IDs (set these in .env)
FIXTURES_CHANNEL_ID = int(os.getenv("FIXTURES_CHANNEL_ID", "0"))
LIVE_CHANNEL_ID = int(os.getenv("LIVE_CHANNEL_ID", "0"))

# Daily post times (UTC)
DAILY_FIXTURES_HOUR = int(os.getenv("DAILY_FIXTURES_HOUR", "7"))
DAILY_FIXTURES_MINUTE = int(os.getenv("DAILY_FIXTURES_MINUTE", "0"))

# Live score update interval (seconds)
LIVE_UPDATE_INTERVAL = int(os.getenv("LIVE_UPDATE_INTERVAL", "60"))

# Leagues to follow by default (API-Football league IDs)
# 39=EPL, 140=LaLiga, 135=Serie A, 78=Bundesliga, 61=Ligue 1, 2=Champions League
DEFAULT_LEAGUES = [39, 140, 135, 78, 61, 2]

API_FOOTBALL_BASE = "https://v3.football.api-sports.io"

# Cache TTL in seconds
CACHE_TTL_FIXTURES = 300   # 5 min
CACHE_TTL_LIVE = 45        # 45 sec
CACHE_TTL_ODDS = 3600      # 1 hour
