"""
Offline test — exercises formatters with realistic mock fixture/odds data.
Run: python test_mock.py
"""
import sys, os, asyncio, json
sys.path.insert(0, os.path.dirname(__file__))

from formatters import fixtures_embed, live_embed, odds_embed
from datetime import datetime, timezone

# ── Mock data matching API-Football v3 response shape ─────────────────────────

def make_fixture(fid, home, away, league_id, league_name, ts, status, elapsed, gh, ga):
    return {
        "fixture": {"id": fid, "timestamp": ts, "status": {"short": status, "elapsed": elapsed}},
        "league": {"id": league_id, "name": league_name},
        "teams": {"home": {"name": home}, "away": {"name": away}},
        "goals": {"home": gh, "away": ga},
    }


NOW = int(datetime.now(tz=timezone.utc).timestamp())
H = 3600

FIXTURES = [
    make_fixture(1001, "Arsenal",         "Chelsea",      39,  "Premier League",    NOW + 1*H, "NS",  None, None, None),
    make_fixture(1002, "Liverpool",        "Man City",     39,  "Premier League",    NOW + 2*H, "NS",  None, None, None),
    make_fixture(1003, "Barcelona",        "Real Madrid",  140, "La Liga",           NOW - 30*60, "1H", 34, 1, 0),
    make_fixture(1004, "Bayern Munich",    "Dortmund",     78,  "Bundesliga",        NOW - 65*60, "HT", 45, 2, 1),
    make_fixture(1005, "PSG",              "Marseille",    61,  "Ligue 1",           NOW + 3*H, "NS",  None, None, None),
    make_fixture(1006, "Inter Milan",      "AC Milan",     135, "Serie A",           NOW - 80*60, "2H", 80, 1, 1),
    make_fixture(1007, "Man City",         "Real Madrid",  2,   "Champions League",  NOW + 5*H, "NS",  None, None, None),
]

LIVE_FIXTURES = [f for f in FIXTURES if f["fixture"]["status"]["short"] in ("1H", "HT", "2H", "ET")]

ODDS_DATA = [{
    "bookmakers": [{
        "name": "Bet365",
        "bets": [
            {"name": "Match Winner", "values": [
                {"value": "Home", "odd": "1.85"},
                {"value": "Draw", "odd": "3.40"},
                {"value": "Away", "odd": "4.20"},
            ]},
            {"name": "Both Teams To Score", "values": [
                {"value": "Yes", "odd": "1.72"},
                {"value": "No",  "odd": "2.05"},
            ]},
            {"name": "Goals Over/Under", "values": [
                {"value": "Over 2.5",  "odd": "1.90"},
                {"value": "Under 2.5", "odd": "1.88"},
            ]},
            {"name": "Double Chance", "values": [
                {"value": "Home/Draw", "odd": "1.10"},
                {"value": "Home/Away", "odd": "1.30"},
                {"value": "Draw/Away", "odd": "1.95"},
            ]},
        ],
    }]
}]

# ── Pretty-print embeds as terminal text ──────────────────────────────────────

def print_embed(embed):
    print(f"\n{'═'*60}")
    print(f"  {embed.title}")
    if embed.description:
        print(f"  {embed.description}")
    print(f"{'─'*60}")
    for field in embed.fields:
        print(f"  {field.name}")
        print(f"    {field.value}")
    if embed.footer:
        print(f"  [{embed.footer.text}]")

# ── Run tests ─────────────────────────────────────────────────────────────────

print("\n" + "█"*60)
print("  /today — Today's Fixtures")
print("█"*60)
for embed in fixtures_embed(FIXTURES):
    print_embed(embed)

print("\n" + "█"*60)
print("  /live — Live Scores")
print("█"*60)
print_embed(live_embed(LIVE_FIXTURES))

print("\n" + "█"*60)
print("  /odds 1003 — Barcelona vs Real Madrid")
print("█"*60)
barca_match = next(f for f in FIXTURES if f["fixture"]["id"] == 1003)
print_embed(odds_embed(barca_match, ODDS_DATA))

print("\n" + "█"*60)
print("  /live — No matches (off-peak)")
print("█"*60)
print_embed(live_embed([]))

print()
