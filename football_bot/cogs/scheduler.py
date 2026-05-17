import aiohttp
import discord
from discord.ext import commands, tasks
from datetime import datetime, timezone, time as dtime
from api_client import get_fixtures_today, get_live_fixtures
from formatters import fixtures_embed, live_embed
from config import (
    FIXTURES_CHANNEL_ID,
    LIVE_CHANNEL_ID,
    DAILY_FIXTURES_HOUR,
    DAILY_FIXTURES_MINUTE,
    LIVE_UPDATE_INTERVAL,
    DEFAULT_LEAGUES,
)


class Scheduler(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self._live_message: discord.Message | None = None
        self.daily_fixtures.start()
        self.live_scores.start()

    def cog_unload(self):
        self.daily_fixtures.cancel()
        self.live_scores.cancel()

    @tasks.loop(time=dtime(hour=DAILY_FIXTURES_HOUR, minute=DAILY_FIXTURES_MINUTE, tzinfo=timezone.utc))
    async def daily_fixtures(self):
        channel = self.bot.get_channel(FIXTURES_CHANNEL_ID)
        if not channel or not isinstance(channel, discord.TextChannel):
            return
        async with aiohttp.ClientSession() as session:
            fixtures = await get_fixtures_today(session, DEFAULT_LEAGUES)
        embeds = fixtures_embed(fixtures)
        await channel.send(content="⚽ **Good morning! Here are today's fixtures:**", embeds=embeds[:10])

    @daily_fixtures.before_loop
    async def before_daily(self):
        await self.bot.wait_until_ready()

    @tasks.loop(seconds=LIVE_UPDATE_INTERVAL)
    async def live_scores(self):
        channel = self.bot.get_channel(LIVE_CHANNEL_ID)
        if not channel or not isinstance(channel, discord.TextChannel):
            return
        async with aiohttp.ClientSession() as session:
            fixtures = await get_live_fixtures(session, DEFAULT_LEAGUES)

        embed = live_embed(fixtures)

        # Edit existing message if possible; otherwise post new and pin it
        if self._live_message:
            try:
                await self._live_message.edit(embed=embed)
                return
            except discord.NotFound:
                self._live_message = None

        if fixtures:
            self._live_message = await channel.send(embed=embed)
            try:
                await self._live_message.pin()
            except discord.Forbidden:
                pass

    @live_scores.before_loop
    async def before_live(self):
        await self.bot.wait_until_ready()


async def setup(bot: commands.Bot):
    await bot.add_cog(Scheduler(bot))
