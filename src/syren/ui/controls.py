from __future__ import annotations

import random
from typing import TYPE_CHECKING

import discord

from syren.audio.extractor import format_duration

if TYPE_CHECKING:
    from syren.audio.player import GuildPlayer


def build_player_embed(player: GuildPlayer) -> discord.Embed:
    track = player.current
    if not track:
        return discord.Embed(
            description="Queue is empty. Use `/play`",
            color=discord.Color.dark_gray(),
        )

    title_line = f"[{track.title}]({track.webpage_url})"
    if track.artist:
        title_line = f"{title_line} — {track.artist}"

    lines = [
        title_line,
        f"Duration: {format_duration(track.duration)}",
    ]
    if track.requester_mention:
        lines.append(f"Requested by: {track.requester_mention}")

    is_paused = bool(player.voice_client and player.voice_client.is_paused())
    status_parts = [
        f"Track 1 of {len(player.queue) + 1}",
        f"🔊 {int(player.volume * 100)}%",
    ]
    if player.autoplay:
        status_parts.append("♾️ Autoplay")
    if player.loop_mode != "off":
        icon = "🔂" if player.loop_mode == "track" else "🔁"
        status_parts.append(f"{icon} {player.loop_mode.title()}")
    if is_paused:
        status_parts.append("⏸️ Paused")

    embed = discord.Embed(
        description="\n".join(lines),
        color=discord.Color.orange()
        if is_paused
        else discord.Color.from_rgb(43, 179, 192),
    )
    if track.thumbnail:
        embed.set_thumbnail(url=track.thumbnail)
    embed.set_footer(text=" • ".join(status_parts))
    return embed


class PlayerControlsView(discord.ui.View):
    def __init__(self, player: GuildPlayer) -> None:
        super().__init__(timeout=None)
        self.player = player
        self._sync_buttons()

    def _sync_buttons(self) -> None:
        is_paused = bool(
            self.player.voice_client and self.player.voice_client.is_paused()
        )
        self.pause_resume.emoji = "▶️" if is_paused else "⏸️"
        self.pause_resume.style = discord.ButtonStyle.success

        self.autoplay_btn.style = (
            discord.ButtonStyle.primary
            if self.player.autoplay
            else discord.ButtonStyle.secondary
        )

        self.loop_btn.emoji = "🔂" if self.player.loop_mode == "track" else "🔁"
        self.loop_btn.style = (
            discord.ButtonStyle.primary
            if self.player.loop_mode != "off"
            else discord.ButtonStyle.secondary
        )

    async def _check_voice(self, interaction: discord.Interaction) -> bool:
        member = interaction.user
        if (
            not isinstance(member, discord.Member)
            or not member.voice
            or not member.voice.channel
        ):
            await interaction.response.send_message(
                "Join a voice channel first.", ephemeral=True
            )
            return False
        if (
            self.player.voice_client
            and self.player.voice_client.channel != member.voice.channel
        ):
            await interaction.response.send_message(
                "You're in a different voice channel.", ephemeral=True
            )
            return False
        return True

    @discord.ui.button(emoji="🔀", style=discord.ButtonStyle.secondary, row=1)
    async def shuffle_btn(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button[PlayerControlsView],
    ) -> None:
        if not await self._check_voice(interaction):
            return
        if len(self.player.queue) > 1:
            items = list(self.player.queue)
            random.shuffle(items)
            self.player.queue.clear()
            self.player.queue.extend(items)
        await interaction.response.send_message(
            "Queue shuffled.", ephemeral=True, delete_after=3
        )

    @discord.ui.button(emoji="⏮️", style=discord.ButtonStyle.secondary, row=0)
    async def prev_btn(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button[PlayerControlsView],
    ) -> None:
        if not await self._check_voice(interaction):
            return
        if self.player.current:
            self.player.queue.appendleft(self.player.current)
        self.player.skip()
        await interaction.response.send_message(
            "Restarting track.", ephemeral=True, delete_after=3
        )

    @discord.ui.button(emoji="⏸️", style=discord.ButtonStyle.success, row=0)
    async def pause_resume(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button[PlayerControlsView],
    ) -> None:
        if not await self._check_voice(interaction):
            return
        vc = self.player.voice_client
        if not vc:
            await interaction.response.send_message("Bot isn't in a channel.", ephemeral=True)
            return
        if vc.is_playing():
            vc.pause()
        elif vc.is_paused():
            vc.resume()
        self._sync_buttons()
        await interaction.response.edit_message(
            embed=build_player_embed(self.player),
            view=self,
        )

    @discord.ui.button(emoji="⏭️", style=discord.ButtonStyle.secondary, row=0)
    async def skip_btn(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button[PlayerControlsView],
    ) -> None:
        if not await self._check_voice(interaction):
            return
        self.player.skip()
        await interaction.response.send_message(
            "Skipping track.", ephemeral=True, delete_after=3
        )

    @discord.ui.button(emoji="🔁", style=discord.ButtonStyle.secondary, row=1)
    async def loop_btn(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button[PlayerControlsView],
    ) -> None:
        if not await self._check_voice(interaction):
            return
        order = ("off", "track", "queue")
        next_idx = (order.index(self.player.loop_mode) + 1) % len(order)
        self.player.loop_mode = order[next_idx]
        self._sync_buttons()
        await interaction.response.edit_message(
            embed=build_player_embed(self.player),
            view=self,
        )

    @discord.ui.button(emoji="⏹️", style=discord.ButtonStyle.danger, row=0)
    async def stop_btn(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button[PlayerControlsView],
    ) -> None:
        if not await self._check_voice(interaction):
            return
        self.player.clear()
        self.player.autoplay = False
        await interaction.response.edit_message(
            embed=discord.Embed(
                description="no more music bratishka skibidishka",
                color=discord.Color.red(),
            ),
            view=None,
        )
        if self.player.voice_client:
            await self.player.voice_client.disconnect()

    @discord.ui.button(emoji="♾️", style=discord.ButtonStyle.secondary, row=1)
    async def autoplay_btn(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button[PlayerControlsView],
    ) -> None:
        if not await self._check_voice(interaction):
            return
        self.player.autoplay = not self.player.autoplay
        self._sync_buttons()
        await interaction.response.edit_message(
            embed=build_player_embed(self.player),
            view=self,
        )

    @discord.ui.button(emoji="📜", style=discord.ButtonStyle.secondary, row=1)
    async def queue_btn(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button[PlayerControlsView],
    ) -> None:
        if not self.player.queue:
            await interaction.response.send_message("Queue is empty.", ephemeral=True)
            return
        lines = [
            f"`{i}.` [{t.title}]({t.webpage_url}) — {format_duration(t.duration)}"
            for i, t in enumerate(list(self.player.queue)[:10], start=1)
        ]
        await interaction.response.send_message(
            embed=discord.Embed(
                title="Queue",
                description="\n".join(lines),
                color=discord.Color.blurple(),
            ),
            ephemeral=True,
        )
