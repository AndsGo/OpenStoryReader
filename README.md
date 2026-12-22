<p align="center"><img src="docs/media/logo.png" width="104" alt="OpenStoryReader"></p>
<h1 align="center">OpenStoryReader</h1>
<p align="center"><strong>Turn PDF picture books and MP3s into synchronized read-aloud books — local-first, zero cloud, built for families.</strong></p>
<p align="center">
  <a href="https://andsgo.github.io/OpenStoryReader/"><strong>▶ Live Web Demo (No Install)</strong></a> ·
  <a href="https://youtu.be/nXIB7cK2xCY"><strong>📺 Watch on YouTube</strong></a> ·
  <a href="https://github.com/AndsGo/OpenStoryReader/releases/latest"><strong>⬇ Download Windows Portable ZIP</strong></a>
</p>
<p align="center">
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="docs/guide.md">Handbook</a> ·
  <a href="docs/book-format.md">Book Format</a> ·
  <a href="CHANGELOG.md">v1.9.2 notes</a> ·
  <a href="ROADMAP.md">Roadmap</a>
</p>

<p align="center">
  <a href="https://github.com/AndsGo/OpenStoryReader/releases/latest"><img src="https://img.shields.io/github/v/release/AndsGo/OpenStoryReader" alt="Release"></a>
  <a href="https://github.com/AndsGo/OpenStoryReader/actions/workflows/test.yml"><img src="https://img.shields.io/github/actions/workflow/status/AndsGo/OpenStoryReader/test.yml?branch=main&label=tests" alt="Reader tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-AGPL--3.0--only-green" alt="AGPL-3.0"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/Python-3.11%2B-blue" alt="Python 3.11+"></a>
  <a href="compose.yaml"><img src="https://img.shields.io/badge/Docker-Compose-2496ED" alt="Docker Compose"></a>
  <img src="https://img.shields.io/badge/local--first-24624c" alt="Local-first">
</p>

## 90-second walkthrough (with live audio)

https://github.com/user-attachments/assets/7c7ecb60-ac55-4cb9-adf9-522b82a73032

> Full interactive walkthrough on **v1.9.2** (Level A library sample): collapsible level grid, 60Hz synchronized auto-turn with live narration, offline dictionary, read-aloud practice, story activities, illustrated dictation, Warm Night Mode, and password-free QR LAN sharing. Also available on [YouTube (EN with CC)](https://youtu.be/nXIB7cK2xCY) and [Bilibili (中文)](https://www.bilibili.com/video/BV1gZUkz5EVX/).

---

## Why OpenStoryReader?

| Pillar | What you get |
|---|---|
| **Zero-friction read-aloud** | Drag and drop PDFs + MP3s (or whole folders / `.osr.zip` packs) with automatic filename pairing—**no FFmpeg required to import or play**. 60Hz `requestAnimationFrame` auto page-turning with next-page prefetching, speed control, single-page loop, and continuous group playback. |
| **4 offline learning modes** | **Tap-to-lookup** offline English-Chinese dictionary + vocabulary flashcards, **Read aloud** with optional temporary mic comparison, **Story activities** (comprehension + word-tile sentence builder), and **Illustrated dictation** (masked target words right on the original page). |
| **Built for 2,000+ book libraries** | Collapsible auto-wrapping level grid, instant cross-level search, **Continue reading** hero card, "Unread only" filter, 60-card progressive rendering, persistent SQLite hash cache, and eye-friendly **Warm Night Mode** (`🌙/☀`). |
| **Local-first & family-safe** | Books, progress, and per-child profiles stay on your devices—zero cloud accounts, zero telemetry, zero ads. Share to phones & tablets on home Wi-Fi with a **password-free QR pairing code**. |

---

## Quick start (30 seconds)

### Option 1: Windows Portable ZIP (easiest — no Python needed)

1. Download `OpenStoryReader-*-win-x64.zip` from [Releases](https://github.com/AndsGo/OpenStoryReader/releases/latest) (verify against `SHA256SUMS`) and extract the folder.
2. Double-click **`StartReader.cmd`** (or `OpenStoryReader.exe`). Your browser opens `http://127.0.0.1:8766/` automatically with three sample books ready to read.
   - *SmartScreen notice*: The open-source ZIP is unsigned; if Windows SmartScreen warns, choose **More info → Run anyway**.
   - *System tray & updates*: Minimizes cleanly to the Windows system tray (right-click to open or quit) and includes a manual **Check updates** button in the footer.
3. Click **`⚙ Manage → ＋ Import book`** to drop PDF/MP3 files, an entire folder, or a `.osr.zip` / `.osr-cues.zip` book pack.
4. Reading on a phone or iPad? Click **`Phone & tablet → Start LAN sharing`** and scan the QR code on the same Wi-Fi—opens directly with no password typing.

### Option 2: Windows One-Click Updates (managed source install)

1. Install Python 3.12 or 3.13 (`python` on PATH) and extract [source.zip](https://github.com/AndsGo/OpenStoryReader/releases/latest/download/source.zip) to a short, trusted path.
2. Double-click **`Install.cmd`** once, then **`Reader.cmd`** to open `http://127.0.0.1:8770/`.
3. Anytime a new release ships, double-click **`Update.cmd`** to verify `SHA256SUMS`, back up `runtime` & `family`, install, and auto-probe—rolling back automatically if anything fails.

<details>
<summary><strong>Option 3: Run from source (Windows / macOS / Linux) or Docker Compose</strong></summary>

**Windows PowerShell**
```powershell
python -m venv .venv
.venv/Scripts/python.exe packaging/prepare.py
.venv/Scripts/python.exe -m pip install .
.venv/Scripts/python.exe -m openstoryreader
```

**macOS / Linux**
```sh
python3 -m venv .venv
. .venv/bin/activate
python packaging/prepare.py
python -m pip install .
python -m openstoryreader
```

To try only the three bundled sample books without creating a writable library, append `--root src/openstoryreader/examples`.

**Household Docker Compose**: Mount your prepared library read-only with [Docker Compose](docs/guide.md#docker-compose-with-read-only-books) (reader on port `8767`, local parent portal on `8768`).

| Capability | Local Python / Windows App | Household Docker |
|---|---|---|
| Reading, 60Hz auto-turn, phones & tablets | One-click LAN QR sharing | Localhost by default |
| Progress sync, child profiles & parent dashboard | Yes | Yes |
| Import PDFs/MP3s, `.osr.zip` packs & edit timings | Yes | Read-only library |
| Whisper auto-align & batch alignment | Built-in downloader / FFmpeg | Outside container |

</details>

---

## Inside OpenStoryReader (v1.9.2)

| Leveled shelf & Continue reading (Level A sample) | Immersive reader & 60Hz auto-turn |
| --- | --- |
| ![Level A bookshelf with collapsible level grid, Continue reading card and continuous group play](docs/media/shelf-en.png) | ![Immersive reading view with floating arrows, custom audio scrubber and auto-turn](docs/media/reading-en.png) |
| Filter 2,000+ books with a collapsible level grid, resume in one tap, or launch continuous group listening & practice. Supports Warm Night Mode (`🌙/☀`). | Distraction-free canvas with floating side arrows, 60Hz synchronized auto-turn with page prefetching, custom audio scrubber, single-page repeat and speed control. |

### AI-assisted alignment & manual timing review

Open **`⚙ Manage → Processing environment`** to download a local English Whisper model (e.g. `Base.en`) and—on Windows x64—one-click download the standalone `whisper-cli` engine (or use FFmpeg with the Whisper filter) plus English OCR data. Queue an entire level via **`⚙ Manage → Batch auto-align`**, or fine-tune any page by `±0.1s` in the review studio:

![Manual timing review and alignment studio for A-02 My Dog](docs/media/review-en.png)

---

## Learning modes & shareable book packs

- **Tap-to-lookup & Vocabulary**: Tap any word (or open **Word lookup**) for offline [ECDICT](NOTICE.md#offline-english-dictionary--离线英汉词典) Chinese meanings and local US English pronunciation, then review saved flashcards in **Vocabulary**.
- **Read aloud & HTTPS mobile recording**: Listen to the original page, practice speaking, and log attempts in **Reading stats**. Optional temporary microphone recording (up to 2 min, never uploaded, auto-erased on page change) works on `localhost` or on phones/tablets via the [family HTTPS guide](docs/guide.md#family-https-recording).
- **Story activities**: Page-specific comprehension questions, open discussion prompts, and word-tile sentence building—100% offline with zero data sent or recorded ([Activity guide](docs/guide.md#story-activities)).
- **Illustrated dictation**: Masks every detected occurrence of the target word right on the original book page across **Listen and choose**, **Build the word**, **Type the word**, and **Full sentence**, with automatic mistake review.
- **Shareable `.osr.zip` & `.osr-cues.zip` packs**: Export or import clean books or media-free timing recipes matched by SHA-256 via `⚙ Manage → Export book pack` or `python -m openstoryreader.tools.pack`. See [Book Format](docs/book-format.md).

---

## Community, privacy & license

- **Language**: Automatically detects browser language (English or Simplified Chinese) and can be switched anytime from the header.
- **Docs**: [Handbook](docs/guide.md) · [Book Format](docs/book-format.md) · [Changelog](CHANGELOG.md) · [Roadmap](ROADMAP.md) · [Tests & acceptance](docs/acceptance.md)
- **Contribute & policies**: [Contributing](CONTRIBUTING.md) · [Code of Conduct](CODE_OF_CONDUCT.md) · [Privacy](PRIVACY.md) · [Security](SECURITY.md)

Project code is licensed under [AGPL-3.0-only](LICENSE). Check [sample rights](docs/rights.md) and [third-party notices](NOTICE.md) before redistribution. Only import books and audio you have permission to use.
