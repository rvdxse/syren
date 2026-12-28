import asyncio
import re
import subprocess
import sys
import time
from collections import deque
from typing import Literal

import discord
from yt_dlp import YoutubeDL

if not discord.opus.is_loaded():
    discord.opus.load_opus("libopus.so.0")

from syren.audio.extractor import Track
from syren.config import settings
from syren.ui.controls import PlayerControlsView, build_player_embed

YDL_AUTOPLAY_OPTS = {
    "quiet": True,
    "no_warnings": True,
    "extract_flat": True,
    "playlist_items": "2-15",
}

MAX_CONSECUTIVE_ERRORS = 3


def _video_id(url: str) -> str | None:
    match = re.search(r"(?:v=|youtu\.be/)([A-Za-z0-9_-]{11})", url)
    return match.group(1) if match else None


async def get_autoplay_track(last_track: Track, history: set[str]) -> Track | None:
    vid = _video_id(last_track.webpage_url)
    loop = asyncio.get_running_loop()

    def _is_valid_entry(entry: dict) -> bool:
        duration = entry.get("duration")
        if duration is not None and (duration < 30 or duration > 900):
            return False
        return entry.get("live_status") not in ("is_live", "is_upcoming")

    def _extract() -> Track | None:
        if vid:
            mix_url = f"https://www.youtube.com/watch?v={vid}&list=RD{vid}"
            with YoutubeDL(YDL_AUTOPLAY_OPTS) as ydl:
                info = ydl.extract_info(mix_url, download=False)
                for entry in (info or {}).get("entries") or []:
                    if not entry or not _is_valid_entry(entry):
                        continue
                    url = entry.get("url")
                    if not url:
                        continue
                    if not url.startswith("http"):
                        url = f"https://www.youtube.com/watch?v={url}"
                    if url not in history:
                        return Track(
                            title=entry.get("title", "Unknown"),
                            webpage_url=url,
                            artist=entry.get("uploader"),
                            duration=entry.get("duration"),
                        )

        with YoutubeDL(YDL_AUTOPLAY_OPTS) as ydl:
            info = ydl.extract_info(f"ytsearch5:{last_track.title}", download=False)
            for entry in (info or {}).get("entries") or []:
                if not entry or not _is_valid_entry(entry):
                    continue
                url = entry.get("url")
                if not url:
                    continue
                if not url.startswith("http"):
                    url = f"https://www.youtube.com/watch?v={url}"
                if url not in history:
                    return Track(
                        title=entry.get("title", "Unknown"),
                        webpage_url=url,
                        artist=entry.get("uploader"),
                        duration=entry.get("duration"),
                    )
        return None

    return await loop.run_in_executor(None, _extract)


class GuildPlayer:
    def __init__(self, bot: discord.Client, guild_id: int) -> None:
        self.bot = bot
        self.guild_id = guild_id
        self.queue: deque[Track] = deque()
        self.current: Track | None = None
        self.last_track: Track | None = None
        self.history: set[str] = set()
        self.volume: float = settings.default_volume
        self.autoplay: bool = True
        self.loop_mode: Literal["off", "track", "queue"] = "off"
        self.audio_filter: str | None = None
        self.voice_client: discord.VoiceClient | None = None
        self.panel_message: discord.Message | None = None
        self._consecutive_errors: int = 0
        self._ytdl_proc: subprocess.Popen[bytes] | None = None
        self._prefetch_task: asyncio.Task[None] | None = None
        self._prefetched_autoplay: Track | None = None

    async def _wait_dave_ready(self, timeout: float = 5.0) -> None:
        if not self.voice_client:
            return
        deadline = asyncio.get_running_loop().time() + timeout
        while asyncio.get_running_loop().time() < deadline:
            dave = getattr(self.voice_client._connection, "dave_session", None)
            if dave is None or getattr(dave, "ready", False):
                return
            await asyncio.sleep(0.1)

    def _build_ffmpeg_options(self) -> tuple[str, str]:
        filters: list[str] = [
            "adelay=1500|1500",
            "aresample=async=1:first_pts=0",
        ]
        if self.volume != 1.0:
            filters.append(f"volume={self.volume}")
        if self.audio_filter:
            filters.append(self.audio_filter)
        before = "-fflags +genpts+discardcorrupt"
        options = f'-vn -ar 48000 -ac 2 -filter:a "{",".join(filters)}"'
        return before, options

    def _kill_ytdl_proc(self) -> None:
        proc = self._ytdl_proc
        self._ytdl_proc = None
        if proc and proc.poll() is None:
            try:
                proc.kill()
            except OSError:
                pass

    def _start_ytdl_pipe(
        self, url: str, fast_client: bool = True
    ) -> subprocess.Popen[bytes]:
        self._kill_ytdl_proc()
        cmd = [
            sys.executable,
            "-m",
            "yt_dlp",
            "-f",
            "140/251/bestaudio/18/best",
            "--no-playlist",
            "--no-warnings",
            "--quiet",
        ]
        if fast_client:
            cmd.extend(["--extractor-args", "youtube:player_client=android,ios"])
        cmd.extend(["-o", "-", url])
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        self._ytdl_proc = proc
        return proc

    def _schedule_prefetch(self) -> None:
        if self._prefetch_task and not self._prefetch_task.done():
            return
        if not self.autoplay or not self.last_track or self.queue:
            return
        self._prefetch_task = asyncio.create_task(self._prefetch_autoplay())

    async def _prefetch_autoplay(self) -> None:
        if not self.last_track:
            return
        try:
            self._prefetched_autoplay = await get_autoplay_track(
                self.last_track, self.history
            )
        except Exception:
            self._prefetched_autoplay = None

    async def _send_or_update_panel(
        self, channel: discord.abc.Messageable | None
    ) -> None:
        if not channel:
            return
        embed = build_player_embed(self)
        view = PlayerControlsView(self)
        if self.panel_message:
            try:
                await self.panel_message.delete()
            except discord.HTTPException:
                pass
        self.panel_message = await channel.send(embed=embed, view=view)

    async def _retry_default_client(
        self, track: Track, channel: discord.abc.Messageable | None
    ) -> None:
        if not self.voice_client or not self.voice_client.is_connected():
            return
        proc = self._start_ytdl_pipe(track.webpage_url, fast_client=False)
        before_opts, opts = self._build_ffmpeg_options()
        source = discord.FFmpegPCMAudio(
            proc.stdout,
            pipe=True,
            before_options=before_opts,
            options=opts,
        )

        def after_playback(error: Exception | None) -> None:
            self._kill_ytdl_proc()
            if error:
                print(f"Playback error on guild {self.guild_id}: {error}")
            asyncio.run_coroutine_threadsafe(self.play_next(channel), self.bot.loop)

        self.voice_client.play(source, after=after_playback)

    async def play_next(self, channel: discord.abc.Messageable | None = None) -> None:
        if not self.voice_client or not self.voice_client.is_connected():
            self._kill_ytdl_proc()
            self.current = None
            return

        if self.voice_client.is_playing():
            return

        if self.loop_mode == "track" and self.last_track:
            track = self.last_track
        else:
            if not self.queue:
                if self.autoplay and self.last_track:
                    next_track = self._prefetched_autoplay
                    self._prefetched_autoplay = None
                    if not next_track:
                        next_track = await get_autoplay_track(
                            self.last_track, self.history
                        )
                    if next_track:
                        self.queue.append(next_track)
                    else:
                        self.current = None
                        return
                else:
                    self.current = None
                    return
            track = self.queue.popleft()
            if self.loop_mode == "queue":
                self.queue.append(track)

        self.current = track
        self.last_track = track
        self.history.add(track.webpage_url)
        await self._wait_dave_ready()

        fast_client = False
        try:
            proc = self._start_ytdl_pipe(track.webpage_url, fast_client=fast_client)
        except Exception:
            self._consecutive_errors += 1
            if channel:
                await channel.send(f"Failed to start playback: **{track.title}**")
            if self._consecutive_errors >= MAX_CONSECUTIVE_ERRORS:
                self._consecutive_errors = 0
                self.current = None
                return
            await self.play_next(channel)
            return

        self._consecutive_errors = 0
        started_at = time.monotonic()

        before_opts, opts = self._build_ffmpeg_options()
        source = discord.FFmpegPCMAudio(
            proc.stdout,
            pipe=True,
            before_options=before_opts,
            options=opts,
        )

        def after_playback(error: Exception | None) -> None:
            elapsed = time.monotonic() - started_at
            ytdl_rc = proc.poll()
            self._kill_ytdl_proc()
            if error:
                print(f"Playback error on guild {self.guild_id}: {error}")
            if fast_client and elapsed < 10.0 and ytdl_rc not in (None, 0):
                asyncio.run_coroutine_threadsafe(
                    self._retry_default_client(track, channel), self.bot.loop
                )
                return
            asyncio.run_coroutine_threadsafe(self.play_next(channel), self.bot.loop)

        self.voice_client.play(source, after=after_playback)
        self._schedule_prefetch()
        await self._send_or_update_panel(channel)

    def skip(self) -> None:
        self._kill_ytdl_proc()
        if self.voice_client and self.voice_client.is_playing():
            self.voice_client.stop()

    def clear(self) -> None:
        self._kill_ytdl_proc()
        self._prefetched_autoplay = None
        if self._prefetch_task and not self._prefetch_task.done():
            self._prefetch_task.cancel()
        self.queue.clear()
        self.current = None
