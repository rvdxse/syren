<div align="center">

# 🎵 Syren

**Self-hosted Discord music bot that keeps playing when your queue runs out.**

[![CI](https://img.shields.io/github/actions/workflow/status/rvdxse/syren/ci.yml?branch=main&style=flat-square&label=CI)](https://github.com/rvdxse/syren/actions/workflows/ci.yml)
[![License](https://img.shields.io/github/license/rvdxse/syren?style=flat-square)](LICENSE)
![Python](https://img.shields.io/badge/python-3.12+-3776AB?style=flat-square&logo=python&logoColor=white)
![Arch](https://img.shields.io/badge/docker-amd64%20%7C%20arm64-2496ED?style=flat-square&logo=docker&logoColor=white)

<img src="docs/player.png" alt="Syren player panel" width="420" />

[Quick start](#-quick-start) · [Commands](#-commands) · [Configuration](#%EF%B8%8F-configuration) · [Troubleshooting](#-troubleshooting)

</div>

## ✨ Features

- 🔎 **Search as you type.** `/play` suggests YouTube results, or takes a direct link.
- ♾️ **Autoplay.** When the queue ends, Syren picks a related track from YouTube Radio and prepares it in advance.
- 🎛️ **Player panel.** Pause, skip, replay, shuffle, loop and queue, all on buttons.
- 🔒 **Locked-down container.** Alpine, non-root user, read-only filesystem.

## 🚀 Quick start

Create a bot in the [Developer Portal](https://discord.com/developers/applications) and invite it with the `bot` and `applications.commands` scopes and the **View Channel**, **Send Messages**, **Embed Links**, **Connect** and **Speak** permissions.

```bash
git clone https://github.com/rvdxse/syren && cd syren
cp .env.example .env   # set DISCORD_TOKEN
docker compose up -d
```

<details>
<summary><b>Kubernetes (Helm)</b></summary>

```bash
kubectl create secret generic syren-secret --from-literal=DISCORD_TOKEN=your_token
helm install syren ./charts/syren
```

Settings live in `charts/syren/values.yaml`.
</details>

<details>
<summary><b>Run from source</b></summary>

Requires Python 3.12+, [uv](https://docs.astral.sh/uv/), `ffmpeg`, `libopus` and [Deno](https://deno.com) (used by yt-dlp for YouTube).

```bash
cp .env.example .env   # set DISCORD_TOKEN
make sync
make run
```
</details>

## 💬 Commands

| Command | What it does |
| :--- | :--- |
| `/play <query>` | Play a link or search result, or add it to the queue |
| `/skip` | Skip the current track |
| `/queue` | Show the current track and queue |
| `/stop` | Clear the queue and leave the channel |

**Panel:** ⏮️ replay · ⏸️ pause · ⏭️ skip · ⏹️ stop · 🔀 shuffle · 🔁 loop (off → track → queue) · ♾️ autoplay · 📜 next 10 tracks

## ⚙️ Configuration

| Variable | Default | Description |
| :--- | :--- | :--- |
| `DISCORD_TOKEN` | required | Bot token |
| `DEFAULT_VOLUME` | `0.45` | Volume from `0.0` to `1.0` |
| `STATUS` | empty | "Listening to …" status text |

## 🧩 How it works

```mermaid
flowchart LR
    A["/play"] --> B[Queue]
    B --> C[yt-dlp]
    C -->|pipe| D[FFmpeg]
    D --> E[Voice channel]
    B -. queue empty .-> F[YouTube Radio]
    F --> B
```

## 🩺 Troubleshooting

- **Tracks skip instantly.** YouTube changes often, so rebuild to get a fresh yt-dlp: `docker compose build --no-cache && docker compose up -d`.
- **Fails only on a VPS.** YouTube may be blocking datacenter IPs.
- **No sound outside Docker.** Check that `ffmpeg` and `libopus` are installed.

## 📄 License

[MIT](LICENSE)
