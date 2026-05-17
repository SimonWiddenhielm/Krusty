import discord
from datetime import datetime, timezone


LEAGUE_EMOJIS = {
    39: "🏴󠁧󠁢󠁥󠁮󠁧󠁿",  # EPL
    140: "🇪🇸",          # LaLiga
    135: "🇮🇹",          # Serie A
    78: "🇩🇪",           # Bundesliga
    61: "🇫🇷",           # Ligue 1
    2: "🏆",             # Champions League
}

STATUS_COLORS = {
    "NS": discord.Color.light_grey(),
    "1H": discord.Color.green(),
    "HT": discord.Color.yellow(),
    "2H": discord.Color.green(),
    "ET": discord.Color.orange(),
    "FT": discord.Color.blue(),
    "AET": discord.Color.blue(),
    "PEN": discord.Color.blue(),
    "PST": discord.Color.red(),
    "CANC": discord.Color.red(),
}


def _kickoff(fixture: dict) -> str:
    ts = fixture["fixture"]["timestamp"]
    dt = datetime.fromtimestamp(ts, tz=timezone.utc)
    return dt.strftime("%H:%M UTC")


def _score_line(fixture: dict) -> str:
    home = fixture["teams"]["home"]["name"]
    away = fixture["teams"]["away"]["name"]
    goals = fixture["goals"]
    status = fixture["fixture"]["status"]["short"]
    if status == "NS":
        return f"{home} vs {away}"
    g_home = goals["home"] if goals["home"] is not None else "-"
    g_away = goals["away"] if goals["away"] is not None else "-"
    return f"{home} **{g_home} – {g_away}** {away}"


def fixtures_embed(fixtures: list[dict]) -> list[discord.Embed]:
    if not fixtures:
        embed = discord.Embed(title="No fixtures today", color=discord.Color.light_grey())
        return [embed]

    by_league: dict[tuple, list] = {}
    for f in fixtures:
        league = f["league"]
        key = (league["id"], league["name"])
        by_league.setdefault(key, []).append(f)

    embeds = []
    for (league_id, league_name), matches in by_league.items():
        emoji = LEAGUE_EMOJIS.get(league_id, "⚽")
        embed = discord.Embed(
            title=f"{emoji} {league_name} — Today's Fixtures",
            color=discord.Color.blurple(),
            timestamp=datetime.now(tz=timezone.utc),
        )
        for f in sorted(matches, key=lambda x: x["fixture"]["timestamp"]):
            status = f["fixture"]["status"]["short"]
            elapsed = f["fixture"]["status"].get("elapsed")
            time_str = f"{elapsed}'" if elapsed else _kickoff(f)
            embed.add_field(
                name=f"🕐 {time_str}",
                value=_score_line(f),
                inline=False,
            )
        embeds.append(embed)
    return embeds


def live_embed(fixtures: list[dict]) -> discord.Embed:
    if not fixtures:
        return discord.Embed(
            title="⚽ No live matches right now",
            color=discord.Color.light_grey(),
            timestamp=datetime.now(tz=timezone.utc),
        )

    embed = discord.Embed(
        title="🔴 Live Scores",
        color=discord.Color.green(),
        timestamp=datetime.now(tz=timezone.utc),
    )
    for f in fixtures:
        league = f["league"]["name"]
        status = f["fixture"]["status"]["short"]
        elapsed = f["fixture"]["status"].get("elapsed", "?")
        color_indicator = STATUS_COLORS.get(status, discord.Color.default())
        embed.add_field(
            name=f"**{league}** — {elapsed}'",
            value=_score_line(f),
            inline=False,
        )
    embed.set_footer(text="Updates every minute")
    return embed


def odds_embed(fixture: dict, odds_data: list[dict]) -> discord.Embed:
    home = fixture["teams"]["home"]["name"]
    away = fixture["teams"]["away"]["name"]
    league = fixture["league"]["name"]
    kickoff = _kickoff(fixture)

    embed = discord.Embed(
        title=f"📊 Odds — {home} vs {away}",
        description=f"{league} · Kick-off {kickoff}",
        color=discord.Color.gold(),
        timestamp=datetime.now(tz=timezone.utc),
    )

    if not odds_data:
        embed.add_field(name="No odds available", value="Odds not yet published for this fixture.", inline=False)
        return embed

    for bookmaker in odds_data[:1]:  # show first bookmaker
        bname = bookmaker["bookmakers"][0]["name"] if bookmaker.get("bookmakers") else "N/A"
        embed.set_footer(text=f"Bookmaker: {bname}")
        for bet in bookmaker["bookmakers"][0].get("bets", [])[:4]:
            bet_name = bet["name"]
            values = " · ".join(f"{v['value']}: **{v['odd']}**" for v in bet["values"])
            embed.add_field(name=bet_name, value=values, inline=False)

    return embed
