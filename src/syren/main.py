import asyncio
import logging
import os

import discord
from discord.ext import commands

from syren.config import settings


class SirenBot(commands.Bot):
    def __init__(self) -> None:
        intents = discord.Intents.default()
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self) -> None:
        await self.load_extension("syren.cogs.music")
        await self.tree.sync()

    async def on_ready(self) -> None:
        if settings.status:
            await self.change_presence(
                activity=discord.Activity(
                    type=discord.ActivityType.listening,
                    name=settings.status,
                )
            )
        print(f"Logged in as {self.user}")

async def smoke_test() -> None:
    async with SirenBot() as bot:
        await bot.load_extension("syren.cogs.music")
    print("Smoke test passed")

def main() -> None:
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("discord").propagate = False

    if os.getenv("CI_RUN") == "1":
        asyncio.run(smoke_test())
        return
    
    bot = SirenBot()
    bot.run(settings.discord_token)


if __name__ == "__main__":
    main()
