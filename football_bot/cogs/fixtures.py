import aiohttp
import discord
from discord.ext import commands
from api_client import get_fixtures_today, get_odds, get_live_fixtures
from formatters import fixtures_embed, live_embed, odds_embed
from config import DEFAULT_LEAGUES


class Fixtures(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.hybrid_command(name="today", description="Show today's football fixtures")
    async def today(self, ctx: commands.Context):
        await ctx.defer()
        async with aiohttp.ClientSession() as session:
            fixtures = await get_fixtures_today(session, DEFAULT_LEAGUES)
        embeds = fixtures_embed(fixtures)
        await ctx.send(embeds=embeds[:10])  # Discord max 10 embeds

    @commands.hybrid_command(name="live", description="Show live scores right now")
    async def live(self, ctx: commands.Context):
        await ctx.defer()
        async with aiohttp.ClientSession() as session:
            fixtures = await get_live_fixtures(session, DEFAULT_LEAGUES)
        embed = live_embed(fixtures)
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="odds", description="Show odds for a match by fixture ID")
    async def odds(self, ctx: commands.Context, fixture_id: int):
        await ctx.defer()
        async with aiohttp.ClientSession() as session:
            fixtures = await get_live_fixtures(session, DEFAULT_LEAGUES)
            # Also search today's fixtures for the ID
            today_fixtures = await get_fixtures_today(session, DEFAULT_LEAGUES)
            all_fixtures = fixtures + today_fixtures

        target = next((f for f in all_fixtures if f["fixture"]["id"] == fixture_id), None)
        if not target:
            await ctx.send(f"Fixture `{fixture_id}` not found in today's or live matches.", ephemeral=True)
            return

        async with aiohttp.ClientSession() as session:
            odds_data = await get_odds(session, fixture_id)
        embed = odds_embed(target, odds_data)
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="fixtures", description="List fixture IDs for today (use with /odds)")
    async def fixture_ids(self, ctx: commands.Context):
        await ctx.defer()
        async with aiohttp.ClientSession() as session:
            fixtures = await get_fixtures_today(session, DEFAULT_LEAGUES)

        if not fixtures:
            await ctx.send("No fixtures found for today.")
            return

        lines = []
        for f in sorted(fixtures, key=lambda x: x["fixture"]["timestamp"]):
            fid = f["fixture"]["id"]
            home = f["teams"]["home"]["name"]
            away = f["teams"]["away"]["name"]
            league = f["league"]["name"]
            lines.append(f"`{fid}` · **{home} vs {away}** ({league})")

        embed = discord.Embed(
            title="📋 Today's Fixture IDs",
            description="\n".join(lines) or "None",
            color=discord.Color.blurple(),
        )
        embed.set_footer(text="Use /odds <fixture_id> to see betting odds")
        await ctx.send(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Fixtures(bot))
