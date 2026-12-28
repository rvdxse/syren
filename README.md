<div align="center">

# 🎵 Syren

**A self-hosted Discord music bot with autoplay prefetching, interactive queue controls, and a hardened yt-dlp → FFmpeg audio pipeline.**

<p>
  <img src="https://img.shields.io/badge/Python-3.12+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12+" />
  <img src="https://img.shields.io/badge/discord.py-2.7+-5865F2?style=for-the-badge&logo=discord&logoColor=white" alt="discord.py 2.7+" />
  <img src="https://img.shields.io/badge/Docker-alpine-2496ED?style=for-the-badge&logo=docker&logoColor=white" alt="Docker" />
  <a href="https://github.com/rvdxse/syren/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/rvdxse/syren/ci.yml?branch=main&style=for-the-badge&label=CI" alt="CI" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/rvdxse/syren?style=for-the-badge" alt="License" /></a>
</p>

<p>
  <a href="#features">Features</a> •
  <a href="#quick-start">Quick Start</a> •
  <a href="#configuration">Configuration</a> •
  <a href="#usage--commands">Commands</a> •
  <a href="#architecture">Architecture</a> •
  <a href="#troubleshooting">Troubleshooting</a>
</p>

<p>
  <img src="docs/player.png" alt="Syren player panel" width="420" />
</p>

</div>

---

## Overview

Syren streams audio from YouTube (and other `yt-dlp`-supported platforms) directly into Discord voice channels. It pipes raw audio through `FFmpeg` with async resampling to prevent drift, prefetches related tracks from YouTube Radio mixes for uninterrupted autoplay, and ships as a hardened Docker container.

## Features

- **Slash-command playback** - `/play <query|url>` resolves direct URLs or searches YouTube by name.
- **Autoplay & prefetching** - When the queue drains, Syren fetches related tracks from a YouTube Radio mix (`list=RD...`), filters out shorts/long mixes/livestreams, and pre-caches the next track in the background.
- **Fast-client fallback** - Attempts playback with `android,ios` YouTube player clients first and automatically retries with the default web client (backed by Node.js/JS runtime) if `yt-dlp` exits early.
- **Interactive player panel** - Single live embed with buttons for shuffle, replay, pause/resume, skip, loop mode cycling, stop, autoplay toggle, and ephemeral queue view.
- **Clean `yt-dlp` → `FFmpeg` pipeline** - Streams raw stdout directly into `FFmpeg` with timestamp reconstruction (`+genpts+discardcorrupt`), async resampling (`48 kHz` stereo), startup anti-glitch delay, and volume filtering.
- **Hardened containerization** - Multi-stage Alpine build, non-root `botuser` (UID `10001`), read-only root filesystem, and `/tmp` mounted as `tmpfs`.

## Prerequisites

| Requirement | Detail |
| :--- | :--- |
| **Python** | `>= 3.12` |
| **Package manager** | `uv` (`>= 0.14.0`) |
| **System binaries** | `ffmpeg`, `libopus` (`libopus.so.0`) |
| **Discord Bot Token** | Created in the [Discord Developer Portal](https://discord.com/developers/applications) |
| **Node.js** | Included in Docker image (used by `yt-dlp` for JS extraction) |

> [!IMPORTANT]
> When running outside Docker, `ffmpeg` and `libopus` must be installed on the host and available on `$PATH`. The Docker image installs both automatically.

## Quick Start

### Docker Compose (Recommended)

```bash
git clone https://github.com/rvdxse/syren
cd syren

cp .env.example .env
# Set DISCORD_TOKEN in .env

make up
```

> [!TIP]
> Pin a specific `yt-dlp` version at build time:
> ```bash
> make build YTDLP_VERSION=2026.12.12
> ```

### Pull Pre-built Image

```bash
docker run -d --env-file .env --read-only --tmpfs /tmp ghcr.io/rvdxse/syren:latest
```

### Kubernetes (Helm)

Create a Secret containing your Discord token first:

```bash
kubectl create secret generic syren-secret \
  --from-literal=DISCORD_TOKEN=your_token_here
```

Then install the chart:

```bash
helm install syren ./charts/syren
```

To override defaults (volume, status, image tag, or resource limits), edit `charts/syren/values.yaml` or pass `--set` flags / `-f my-values.yaml`.


### Local Development

```bash
git clone https://github.com/rvdxse/syren
cd syren
make sync

cp .env.example .env
# Set DISCORD_TOKEN in .env

make run
```

## Configuration

Loaded from `.env`.

| Variable | Default | Required | Description |
| :--- | :--- | :---: | :--- |
| `DISCORD_TOKEN` | - | **Yes** | Authentication token from the Discord Developer Portal |
| `DEFAULT_VOLUME` | `0.45` | No | Default playback volume (`0.0` – `1.0`) |
| `STATUS` | - | No | Bot listening activity name (e.g. `music`) |

## Usage & Commands

| Command | Description |
| :--- | :--- |
| `/play <query>` | Search YouTube or play a direct URL; queues if a track is already playing |
| `/skip` | Skip the currently playing track |
| `/stop` | Clear the queue and disconnect from the voice channel |
| `/queue` | Display the current track and up to 10 pending items |

### Interactive Player Panel

| Button | Action |
| :---: | :--- |
| 🔀 | Shuffle the pending queue |
| ⏮️ | Replay the current track (pushes it to the front of the queue) |
| ⏸️ / ▶️ | Pause or resume playback |
| ⏭️ | Skip to the next track |
| 🔁 | Cycle loop mode: `off` → `track` → `queue` → `off` |
| ⏹️ | Stop playback, clear the queue, and disconnect |
| ♾️ | Toggle autoplay (related tracks after the queue empties) |
| 📜 | Show the current queue in an ephemeral embed |

## Architecture

### Project Structure

```text
syren/
├── src/syren/
│   ├── main.py          # Entry point, intents, slash-command sync
│   ├── config.py        # pydantic-settings env loader
│   ├── cogs/
│   │   └── music.py     # Slash commands: /play, /skip, /stop, /queue
│   ├── audio/
│   │   ├── extractor.py # yt-dlp track resolution & duration formatting
│   │   └── player.py    # GuildPlayer: queue, autoplay, pipe, FFmpeg, retry
│   └── ui/
│       └── controls.py  # Player embed & interactive control buttons
├── charts/syren/        # Helm chart for Kubernetes
├── pyproject.toml       # Metadata, dependencies, uv build config
├── Makefile             # Dev targets: sync, run, check, build, up/down/logs
├── Dockerfile           # Multi-stage Alpine build
├── docker-compose.yaml  # Read-only fs, tmpfs /tmp, env_file
└── .env                 # Local config (gitignored)
```

### Playback Flow

```text
User ──▶ /play ──▶ MusicCog ──▶ quick_resolve_track() ──▶ Track
                                                            │
                                                            ▼
                                                GuildPlayer.queue.append()
                                                            │
                                                            ▼
                     play_next() ──▶ yt-dlp (pipe) ──▶ FFmpeg ──▶ VoiceClient
                                                            │
                                                            ▼
                                   _schedule_prefetch() ──▶ get_autoplay_track()
                                   (YouTube Radio mix → history filter → cache)
```

## Troubleshooting

<details>
<summary><b>Bot doesn't join the voice channel</b></summary>

- Confirm the bot was invited with `bot` and `applications.commands` scopes plus `Connect` and `Speak` permissions.
- Make sure the user running `/play` is currently inside a voice channel.

</details>

<details>
<summary><b>Audio is silent or garbled</b></summary>

- Verify `ffmpeg` is installed and accessible on `$PATH`.
- Ensure `libopus.so.0` is present on the host (`player.py` loads it explicitly at startup).

</details>

<details>
<summary><b>yt-dlp extraction fails / skips tracks</b></summary>

- The player attempts `android,ios` first, then automatically falls back to the default `yt-dlp` client if the process exits early (e.g., SABR / exit code `183`).
- After 3 consecutive pipe failures, playback stops and reports `Failed to start playback`.
- On VPS / cloud datacenter IPs, YouTube may require cookies, a PO token, or a residential proxy.

</details>

<details>
<summary><b>Autoplay isn't triggering</b></summary>

- Toggle the ♾️ button on the player panel (autoplay is `on` by default).
- Autoplay filters out livestreams, upcoming premieres, tracks under `30s`, and videos over `15 min`.

</details>

<details>
<summary><b>FFmpeg Filter Chain & Docker Build Args</b></summary>

**Audio filter order in `FFmpegPCMAudio`:**
1. `before_options`: `-fflags +genpts+discardcorrupt`
2. `adelay=1500|1500` - 1.5 s startup buffer per channel
3. `aresample=async=1:first_pts=0` - prevents tempo/pitch drift from pipe chunks
4. `volume=<DEFAULT_VOLUME>` - applied when volume `!= 1.0`

**Docker build arguments:**

| Argument | Default | Description |
| :--- | :--- | :--- |
| `YTDLP_VERSION` | *(latest pre-release)* | Pin `yt-dlp` to a specific version at build time |

</details>
