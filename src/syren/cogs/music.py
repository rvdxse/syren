import discord
from discord import app_commands
from discord.ext import commands

from syren.audio.extractor import (
    quick_resolve_track,
    search_tracks_autocomplete,
)
from syren.audio.player import GuildPlayer


async def play_autocomplete(
    interaction: discord.Interaction,
    current: str,
) -> list[app_commands.Choice[str]]:
    if len(current.strip()) < 2 or current.startswith("http"):
        return []
    try:
        items = await search_tracks_autocomplete(current, limit=5)
    except Exception:
        return []
    return [
        app_commands.Choice(name=item["name"], value=item["value"]) for item in items
    ]


class MusicCog(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.players: dict[int, GuildPlayer] = {}

    def get_player(self, guild_id: int) -> GuildPlayer:
        if guild_id not in self.players:
            self.players[guild_id] = GuildPlayer(self.bot, guild_id)
        return self.players[guild_id]

    @app_commands.command(
        name="play", description="Play a track or add it to the queue"
    )
    @app_commands.describe(query="Track name or link")
    @app_commands.autocomplete(query=play_autocomplete)
    async def play(self, interaction: discord.Interaction, query: str) -> None:
        if (
            not isinstance(interaction.user, discord.Member)
            or not interaction.user.voice
        ):
            await interaction.response.send_message(
                "Join a voice channel first.", ephemeral=True
            )
            return

        await interaction.response.defer()

        voice_channel = interaction.user.voice.channel
        guild = interaction.guild
        if guild is None or voice_channel is None:
            return

        player = self.get_player(guild.id)

        if player.voice_client is None or not player.voice_client.is_connected():
            player.voice_client = await voice_channel.connect(self_deaf=True)
        elif player.voice_client.channel != voice_channel:
            await player.voice_client.move_to(voice_channel)

        try:
            track = await quick_resolve_track(
                query, requester_mention=interaction.user.mention
            )
        except Exception as exc:
            await interaction.followup.send(f"Failed to find track: {exc}")
            return

        player.queue.append(track)

        if not player.voice_client.is_playing() and not player.voice_client.is_paused():
            #await interaction.followup.send(f"Now playing: **{track.title}**")
            await player.play_next(interaction.channel)
        else:
            await interaction.followup.send(f"Queued: **{track.title}**")

    @app_commands.command(name="skip", description="Skip the current track")
    async def skip(self, interaction: discord.Interaction) -> None:
        if interaction.guild is None:
            return
        player = self.get_player(interaction.guild.id)
        player.skip()
        await interaction.response.send_message("Skipped.")

    @app_commands.command(name="stop", description="Clear the queue and disconnect the bot")
    async def stop(self, interaction: discord.Interaction) -> None:
        if interaction.guild is None:
            return
        player = self.get_player(interaction.guild.id)
        player.clear()
        if player.voice_client and player.voice_client.is_connected():
            await player.voice_client.disconnect()
            player.voice_client = None
        await interaction.response.send_message("Disconnected.")

    @app_commands.command(name="queue", description="Show the current queue")
    async def queue_list(self, interaction: discord.Interaction) -> None:
        if interaction.guild is None:
            return
        player = self.get_player(interaction.guild.id)
        lines: list[str] = []
        if player.current:
            lines.append(f"**Now:** {player.current.title}")
        for idx, track in enumerate(player.queue, start=1):
            lines.append(f"{idx}. {track.title}")

        text = "\n".join(lines) if lines else "Queue is empty."
        await interaction.response.send_message(text)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(MusicCog(bot))
