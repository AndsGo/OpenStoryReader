<p align="center"><img src="docs/media/logo.png" width="104" alt="OpenStoryReader"></p>
<h1 align="center">OpenStoryReader</h1>
<p align="center">Turn PDF picture books and MP3s into read-aloud books.</p>
<p align="center"><strong><a href="https://andsgo.github.io/OpenStoryReader/">▶ Live demo · Read three books without installing or signing up</a></strong></p>
<p align="center"><a href="README.zh-CN.md">简体中文</a> · <a href="docs/guide.md">Handbook</a> · <a href="docs/book-format.md">Book Format</a> · <a href="CHANGELOG.md">v1.9.2 notes</a> · <a href="ROADMAP.md">Roadmap</a></p>

[![Release](https://img.shields.io/github/v/release/AndsGo/OpenStoryReader)](https://github.com/AndsGo/OpenStoryReader/releases/latest)
[![Reader tests](https://github.com/AndsGo/OpenStoryReader/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/AndsGo/OpenStoryReader/actions/workflows/test.yml)
[![AGPL](https://img.shields.io/badge/license-AGPL--3.0--only-green)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-blue)](pyproject.toml)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED)](compose.yaml)
![Local-first](https://img.shields.io/badge/local--first-24624c)

Mark where each page starts or use local Whisper to suggest timings. Review and publish them so children can listen and follow along on a computer, tablet or phone. Books and family records stay on your devices. No cloud account required.

**Language** · The installed reader and [live demo](https://andsgo.github.io/OpenStoryReader/) follow your browser language automatically (Chinese or English) and can be switched from the header menu at any time. On first launch, the local reader creates a writable default library seeded with the three sample books—no account or PIN setup required.

The live demo narrates all 11 pages with synthetic English speech, automatic turns, speed controls and repeat. It saves no progress. The local examples below keep silent pages for manual practice.

![From the Level A bookshelf to A-02 My Dog with synchronized automatic page turns](docs/media/demo-en.gif)

*Silent screen capture with condensed timing on v1.9.2 (Level A sample library): opening `A-02 · My Dog` from the shelf and following synchronized auto-turns through the story.*

## Quick start: Windows portable ZIP (easiest)

1. Download `OpenStoryReader-*-win-x64.zip` from [Releases](https://github.com/AndsGo/OpenStoryReader/releases/latest) (verify against `SHA256SUMS`) and extract the whole archive.
2. Double-click **StartReader.cmd** (or `OpenStoryReader.exe`). Your browser opens `http://127.0.0.1:8766/` automatically.
   - The ZIP is unsigned; if Windows SmartScreen warns you, choose **More info → Run anyway**.
   - If Windows reports a missing `vcruntime140.dll`, install the Microsoft Visual C++ x64 Redistributable shown in the prompt.
3. Read the three included books or click **+ Import book** to drop PDF/MP3 files or an entire folder (matching PDF and MP3 filenames are paired automatically). **No Python or FFmpeg is required to import and play MP3s.**
4. Want to read on a phone or tablet? Click **Phone & tablet → Start LAN sharing** and scan the QR code on the same Wi-Fi to open directly—no password typing required. Use **Check updates** in the footer anytime (only connects when clicked); the Windows portable app also adds a system tray icon (right-click to open or quit).

## Windows one-click updates (managed source install)

1. Install Python 3.12 or 3.13 with `python` on PATH. Extract the official [source.zip](https://github.com/AndsGo/OpenStoryReader/releases/latest/download/source.zip) to a short, trusted path. Keep this folder for the launchers.
2. Double-click **Install.cmd** once, then **Reader.cmd** to open http://127.0.0.1:8770/ and choose your library. Installation requires internet access. You can make desktop shortcuts to the scripts.
3. Wait for learning sync and imports to finish. Double-click **Update.cmd** to check GitHub and install a newer stable release automatically. If already current, the reader keeps running.

The managed installation uses `%LOCALAPPDATA%\OpenStoryReader`. The updater checks GitHub asset digests and SHA256SUMS before building. It pauses the managed reader, saves runtime and family ZIPs in `backups`, then checks the new version against a database copy. Failed installation or validation restores the previous runtime. After an interruption, run **Update.cmd** again before reading. Keep backups private and back up your external books separately.

Existing source installs and Docker deployments remain separate. To reuse a local profile, stop both readers, back up both data folders and copy the old learning and access databases together into the empty managed `family` folder before first launch. Select the same library location. Never overwrite a populated profile. Docker users should rebuild with their existing volumes.

## Try the three examples

Extract [source.zip](https://github.com/AndsGo/OpenStoryReader/releases/latest/download/source.zip) and open a terminal in the folder containing pyproject.toml. Use Python 3.11+. Importing and playing MP3s works out of the box without FFmpeg; FFmpeg with the Whisper filter is only needed for automatic alignment. Prebuilt Docker images are not yet published.

**Windows PowerShell**

~~~powershell
python -m venv .venv
.venv/Scripts/python.exe packaging/prepare.py
.venv/Scripts/python.exe -m pip install .
.venv/Scripts/python.exe -m openstoryreader --root src/openstoryreader/examples
~~~

**macOS / Linux**

~~~sh
python3 -m venv .venv
. .venv/bin/activate
python packaging/prepare.py
python -m pip install .
python -m openstoryreader --root src/openstoryreader/examples
~~~

Open [the reader](http://127.0.0.1:8766). Choose **All books → The Night Train → Play narration**. Watch the red train give way to a green light. Use **Next** (next) for the last page. Search for Night from any level. Clear the search to return to the selected level. Stop the server with Ctrl+C.

## Choose how to run

| Capability | Local Python | Household Docker |
|---|---|---|
| Reading, automatic turns, phones and tablets | Enable sharing for LAN | Localhost by default |
| Progress sync, child profiles and parent controls | Yes | Yes |
| Import PDFs and MP3s, edit timings | Local management page | Read-only library |
| OCR and Whisper alignment | Optional tools required | Outside the container |

**Create books** by restarting without `--root src/openstoryreader/examples`—first launch creates a default writable library automatically (no PIN or `ffprobe` required to import and play MP3s). Pages without cues can be turned manually.

**Share at home** by mounting your prepared library with [Docker Compose](docs/guide.md#docker-compose-with-read-only-books). The reader defaults to port 8767 and parent management to 8768.

## Inside the reader

| Leveled shelf & Continue reading (Level A sample) | Immersive reader & auto-turn |
| --- | --- |
| ![Level A bookshelf with collapsible level grid, Continue reading card and continuous group play](docs/media/shelf-en.png) | ![Immersive reading view with floating arrows, custom audio scrubber and auto-turn](docs/media/reading-en.png) |
| Filter 2,000+ books with a collapsible level grid, resume in one tap, or launch continuous group listening & practice. Supports Warm Night Mode (`🌙/☀`). | Distraction-free canvas with floating side arrows, 60Hz synchronized auto-turn with page prefetching, custom audio scrubber, single-page repeat and speed control. |

### Dictation

Open **The Night Train → Dictation → Current page → Start dictation** in the installed reader. Each question shows the illustrated page. **Listen and choose**, **Build the word** and **Type the word** cover every detected occurrence of the answer. **Advanced · Full sentence** hides all detected text. Type the sentence in order, keeping apostrophes in contractions. The reader ignores case and common punctuation and points to the first mismatch.

- Choose **Whole book** for up to ten consecutive questions. Repeated patterns favor words that change. On the shelf, **Dictation** opens your review queue or vocabulary.
- In all three word modes, listen to the whole page and use the sentence number to find the gap. This keeps the word in context even if the narrator pauses mid-sentence. **Slow audio** repeats the same passage. **Synthetic word** plays the word alone only when you ask.
- **Full sentence** still uses pauses to locate the sentence and plays the page if the boundary is unclear. **Synthetic narration** marks generated tracks or a locally spoken sentence when page audio or timing is unavailable.
- Choose **Vocabulary** for saved words or **Review mistakes** for missed, skipped or hinted questions. Answer independently to clear a question. For words without a page reference, the reader searches the current book and your reading history. **Matching page** means a page containing the word, possibly different from the original. Unmatched words stay saved.

Scans need English OCR. Text order, recognition and timing can affect masks and audio. If no suitable sentence is available, try another page or the whole book.

[Privacy](PRIVACY.md) · Typed answers are checked in the browser. No microphone or external speech service is needed. The GitHub Pages demo is for reading only. The shelf and reader screenshots above show v1.9.2.

### Talk about the story

Open **The Night Train → Story activities** in the Python or Docker reader. Narration pauses while the current page stays visible. Change pages inside the activity or return to reading at any time.

1. **Understand the page** — Answer “What color is the train?” Use a hint, try again and select **Find evidence** to point out evidence in the picture or text.
2. **Discuss the story** — Imagine the sound of the train. Pick **I have an idea** to explain why, change the question or take turns with a reading partner.
3. **Speak English** — Arrange word tiles to build “A red train.” Choose a starter like “I see …” or “I think …” to say something new.

All 11 sample pages have tailored questions. For other books, local rules use selected English words and phrases, with picture prompts when clues are missing. Activities use a fixed vocabulary and prompts. No microphone, answer storage, answer uploads or grading of free speech. Parents should review imported material. [Activity guide](docs/guide.md#story-activities) · [Privacy](PRIVACY.md)

### Record on a phone or tablet

Use the [family HTTPS setup](docs/guide.md#family-https-recording) for Python or Docker. A parent sets up a trusted certificate on each device, checks the new device code and enables recording. Open the secure family address in a supported mobile browser. No recordings are sent to the server. The local HTTP parent portal stays on the host.

### Practice one page aloud

Open **The Night Train → Read aloud** in the installed reader. Tap **Listen to original** to hear this page at the selected speed. Read aloud, then choose **Finish practice** to log one attempt. See **Reading stats → Read-aloud sessions** for dates, books, pages and counts. You can practice without recording or without a soundtrack.

Recording is off by default. A parent can enable temporary recording for everyone in this library in **⚙ Manage → Devices & recording**. On the host computer, use [localhost](http://localhost:8766/) or [127.0.0.1](http://127.0.0.1:8766/), click **Record** and approve microphone access. Stop and select **Listen to me** or **Original → My recording**. Ordinary LAN HTTP pages cannot record. The public Pages preview does not use the microphone.

Only the current take is available for playback, up to two minutes. Delete it anytime. Changing page, finishing, leaving or hiding the tab discards it. Only practice counts and their associated metadata sync and enter backups. See [privacy](PRIVACY.md).

### Tap a word and review it later

In the Python or Docker reader, open **The Night Train** and tap **train**. The story pauses while a local English voice reads the word. The card shows Chinese meanings. Use **Word lookup** to pick a word from the page or type one. For image-only pages, choose **Scan page** with English OCR installed.

Choose **＋ Add to vocabulary**, return to the shelf and open **Vocabulary → Start review**. Try to recall the meaning before revealing it. Mark the card **Practice again** to keep it for the next round or **Mastered** to set it aside. Each reader has a separate list that syncs through the family server and travels with database backups.

The [offline dictionary](NOTICE.md#offline-english-dictionary--离线英汉词典) includes common ECDICT entries and inflections. Meanings and synthetic US English pronunciation are independent of sentence context. Unlisted words can still be spoken and saved. The static Pages demo remains a reading preview.

### Make a narrated book

1. In the local Python app, open **⚙ Manage → ＋ Import book**. Drop one PDF/MP3, an entire folder (auto-paired by filename), or a shareable `.osr.zip` / `.osr-cues.zip` book pack (see [Book Format](docs/book-format.md)). PDF-only books can go straight onto the shelf; importing and playing MP3s works without `ffprobe`.
2. For automatic page-turn alignment, open **⚙ Manage → Processing environment**, download an English Whisper model (e.g. `Base.en`) and—on Windows x64—click **Download Whisper engine** (or install FFmpeg with the Whisper filter). Scans need English OCR. You can also queue an entire level with **⚙ Manage → Batch auto-align**.
3. Click **Add & align**. Generate suggestions or mark times manually. Alternatively choose **Add only** to import now and open **Align audio** later.
4. Preview the opening in context, adjust by 0.1 seconds and confirm. Enable automatic preview on page changes to keep listening. The second question in this example starts at about 2.44 seconds.
5. Jump to the next pending page, mark silent or uncertain pages and publish confirmed timings. Save a draft before leaving.

[Processing settings](docs/guide.md#processing-settings) · Only an explicit model download contacts Hugging Face. Books, recordings and profiles stay local. Existing offline models still work.

![Manual timing review and alignment studio for A-02 My Dog](docs/media/review-en.png)

The [handbook](docs/guide.md) covers device approvals, reading goals, backups and upgrades. Keep a stopped copy of both databases before upgrading.

## Community

[Contribute](CONTRIBUTING.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [Tests and results](docs/acceptance.md) · [Changes](CHANGELOG.md)

Use the [issue templates](.github/ISSUE_TEMPLATE) for public bugs and suggestions. Keep vulnerabilities and family data out of public reports. See [security](SECURITY.md) and [privacy](PRIVACY.md).

Project code uses [AGPL-3.0-only](LICENSE). Check [sample rights](docs/rights.md) and [third-party notices](NOTICE.md) before redistribution. Bring books and audio you have permission to use.
