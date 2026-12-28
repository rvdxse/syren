import asyncio
from dataclasses import dataclass
from typing import Any, cast

import yt_dlp

YTDL_OPTIONS = {
    "format": "251/140/bestaudio/best",
    "noplaylist": True,
    "quiet": True,
    "no_warnings": True,
    "skip_download": True,
    "default_search": "ytsearch",
    "source_address": "0.0.0.0",
}

YTDL_SEARCH_OPTIONS = {
    "quiet": True,
    "no_warnings": True,
    "extract_flat": True,
    "skip_download": True,
}

_ytdl = yt_dlp.YoutubeDL(cast(Any, YTDL_OPTIONS))
_ytdl_search = yt_dlp.YoutubeDL(cast(Any, YTDL_SEARCH_OPTIONS))


def format_duration(seconds: float | None) -> str:
    if not seconds:
        return "Live"
    total = int(seconds)
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


@dataclass(slots=True)
class Track:
    title: str
    webpage_url: str
    stream_url: str | None = None
    headers: dict[str, str] | None = None
    artist: str | None = None
    duration: int | None = None
    thumbnail: str | None = None
    requester_mention: str | None = None


async def resolve_track(query: str, requester_mention: str | None = None) -> Track:
    loop = asyncio.get_running_loop()
    info = await loop.run_in_executor(
        None, lambda: _ytdl.extract_info(query, download=False)
    )
    if "entries" in info:
        entries = cast(list[Any], info["entries"])
        info = entries[0]
    return Track(
        title=info.get("title") or "Unknown",
        webpage_url=info.get("webpage_url") or query,
        stream_url=info.get("url"),
        headers=info.get("http_headers"),
        artist=info.get("artist") or info.get("uploader"),
        duration=info.get("duration"),
        thumbnail=info.get("thumbnail"),
        requester_mention=requester_mention,
    )


async def search_tracks_autocomplete(
    query: str, limit: int = 5
) -> list[dict[str, str]]:
    if not query or query.startswith("http"):
        return []
    loop = asyncio.get_running_loop()

    def _search() -> list[dict[str, str]]:
        info = _ytdl_search.extract_info(f"ytsearch{limit}:{query}", download=False)
        results: list[dict[str, str]] = []
        for entry in (info or {}).get("entries") or []:
            title = entry.get("title")
            url = entry.get("url")
            if not title or not url:
                continue
            if not url.startswith("http"):
                url = f"https://www.youtube.com/watch?v={url}"
            dur = format_duration(entry.get("duration"))
            label = f"{title} ({dur})"
            if len(label) > 100:
                label = label[:97] + "..."
            results.append({"name": label, "value": url})
        return results

    return await loop.run_in_executor(None, _search)


async def quick_resolve_track(
    query: str, requester_mention: str | None = None
) -> Track:
    loop = asyncio.get_running_loop()

    def _extract() -> Track:
        target = query if query.startswith("http") else f"ytsearch1:{query}"
        info = _ytdl_search.extract_info(target, download=False)
        if info and "entries" in info:
            entries = cast(Any, info.get("entries"))
            info = cast(Any, next(iter(entries), None)) if entries else None
        if not info:
            return Track(
                title=query,
                webpage_url=query,
                requester_mention=requester_mention,
            )
        url = info.get("webpage_url") or info.get("url") or query
        if not url.startswith("http"):
            url = f"https://www.youtube.com/watch?v={url}"
        return Track(
            title=info.get("title") or query,
            webpage_url=url,
            artist=info.get("uploader") or info.get("channel"),
            duration=info.get("duration"),
            thumbnail=info.get("thumbnail"),
            requester_mention=requester_mention,
        )

    return await loop.run_in_executor(None, _extract)
