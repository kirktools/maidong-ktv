<p align="center">
  <img src="app/src/main/res/drawable-nodpi/ktv_logo.png" width="128" alt="Maidong KTV Logo">
</p>

<h1 align="center">Maidong KTV</h1>

<p align="center">A local & online karaoke application for Android TV</p>

<p align="center">
  <a href="https://github.com/kirktools/maidong-ktv/releases/latest">Latest Release</a> ·
  <a href="https://github.com/kirktools/maidong-ktv/releases">Releases</a> ·
  <a href="https://gitee.com/yangyachao-X/maidong-ktv">Upstream Project</a> ·
  <a href="README.md">简体中文</a>
</p>

> **Fork & Non-Commercial Notice**
>
> This repository is a personal maintenance fork of [yangyachao-X/maidong-ktv](https://gitee.com/yangyachao-X/maidong-ktv) (originally created by **杨家三郎**).
> In accordance with [LICENSE](./LICENSE), this software (source code and APKs) remains **completely free, open-source, and strictly non-commercial**.

## Fork Highlights

- **Single-connection serial iGeba downloads**: Enforces 1 active song and 1 connection at a time to avoid upstream `HTTP 403` rate-limit/concurrency blocks, with improved non-206 diagnostics.
- **Queue & download UX**: Prevents duplicate downloads, clearly distinguishes downloading progress from queued items, adds unready songs directly to the queue, and skips unready songs during playback without removing them.
- **Mobile web remote live progress**: Displays real-time download progress, transfer speed, queue position, and true now-playing status on the LAN mobile remote page.
- **Isolated DEV builds**: `debug` builds use `com.local.ktv.qa`, app name `麦动 DEV`, and `DEV`-badged launcher icons/TV banner so they coexist safely alongside release builds.
- **GitHub Releases updater**: In-app update checks point to [kirktools/maidong-ktv Releases](https://github.com/kirktools/maidong-ktv/releases) with strict variant APK matching.

## Core Features

- **Catalogs**: Bundled offline iGeba catalog (81,801 songs, 4,807 singers, 63 playlists, 7 charts), YC online streaming catalog, local storage, USB drives, and OpenList network drives.
- **Navigation & Remote**: Full Android TV D-pad remote support plus LAN QR-code mobile ordering.
- **Playback**: Windowed & full-screen playback, Media3 ExoPlayer / FFmpeg engines, vocal/accompaniment switching, seeking, audio sync, and song title overlays.
- **Storage**: Local cache (`/storage/emulated/0/MaidongKTV/video/cloud-song`), removable USB drives (`docs/usb-song-import.md`), and OpenList cloud drives (`docs/openlist.md`).

## Installation & Upgrade Notes

- **First-time migration from upstream (`yangyachao-X`)**: Because this fork uses its own release signing certificate, Android requires uninstalling the upstream build once before installing this fork's release APK. Existing songs and caches under `/storage/emulated/0/MaidongKTV` are preserved.
- **Subsequent updates**: Future releases from this repository support in-app updates via [GitHub Releases](https://github.com/kirktools/maidong-ktv/releases) with direct in-place upgrades.

## Local Build & Tests

Requires JDK 17 and Android SDK (`compileSdk 35`, `NDK 27.0.12077973`):

```bash
make help               # List available tasks
make check              # Public-content privacy check + JS check + unit tests
make dev TV=<TV_IP>     # Build DEV-badged debug APK and install via ADB
make release-dry-run    # Preview next release version and tag
make release            # Bump version, tag vX.Y.Z, and push to trigger GitHub Release
```

## Credits

Thanks to the upstream author **杨家三郎** ([yangyachao-X/maidong-ktv](https://gitee.com/yangyachao-X/maidong-ktv)) and upstream contributors **HaoZi**, **survive_thrive**, and **GJtest2024**.
