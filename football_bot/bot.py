import asyncio
import logging
import discord
from discord.ext import commands
from config import DISCORD_TOKEN

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
log = logging.getLogger("football_bot")

COGS = ["cogs.fixtures", "cogs.scheduler"]

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)


@bot.event
async def on_ready():
    log.info("Logged in as %s (ID: %s)", bot.user, bot.user.id)
    await bot.tree.sync()
    log.info("Slash commands synced")
    await bot.change_presence(activity=discord.Activity(
        type=discord.ActivityType.watching, name="⚽ live scores"
    ))


@bot.hybrid_command(name="help", description="Show available commands")
async def help_command(ctx: commands.Context):
    embed = discord.Embed(
        title="⚽ Football Betting Bot — Commands",
        color=discord.Color.blurple(),
    )
    embed.add_field(name="/today · !today", value="Show today's fixtures for all tracked leagues", inline=False)
    embed.add_field(name="/live · !live", value="Show live scores right now", inline=False)
    embed.add_field(name="/fixtures · !fixtures", value="List fixture IDs for today", inline=False)
    embed.add_field(name="/odds <id> · !odds <id>", value="Show betting odds for a specific fixture", inline=False)
    embed.set_footer(text="Data powered by API-Football • Odds from Bet365")
    await ctx.send(embed=embed)


async def main():
    async with bot:
        for cog in COGS:
            await bot.load_extension(cog)
            log.info("Loaded cog: %s", cog)
        await bot.start(DISCORD_TOKEN)


if __name__ == "__main__":
    asyncio.run(main())
