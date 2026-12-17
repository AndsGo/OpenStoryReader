<p align="center"><img src="docs/media/logo.png" width="104" alt="OpenStoryReader"></p>
<h1 align="center">OpenStoryReader</h1>
<p align="center">Turn PDF picture books and MP3s into read-aloud books.</p>
<p align="center"><strong><a href="https://andsgo.github.io/OpenStoryReader/">▶ Live demo · Read three books without installing or signing up</a></strong></p>
<p align="center"><a href="README.zh-CN.md">简体中文</a> · <a href="docs/guide.md">Handbook</a> · <a href="CHANGELOG.md">v1.6.0 notes</a> · <a href="ROADMAP.md">Roadmap</a></p>

[![Release](https://img.shields.io/github/v/release/AndsGo/OpenStoryReader)](https://github.com/AndsGo/OpenStoryReader/releases/latest)
[![Reader tests](https://github.com/AndsGo/OpenStoryReader/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/AndsGo/OpenStoryReader/actions/workflows/test.yml)
[![AGPL](https://img.shields.io/badge/license-AGPL--3.0--only-green)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-blue)](pyproject.toml)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED)](compose.yaml)
![Local-first](https://img.shields.io/badge/local--first-24624c)

Mark where each page starts or use local Whisper to suggest timings. Review and publish them so children can listen and follow along on a computer, tablet or phone. Books and family records stay on your devices. No cloud account required.

**Language** · The installed reader and [live demo](https://andsgo.github.io/OpenStoryReader/) default to English. Select **简体中文** on the shelf or during first setup. The page reloads and remembers your choice in this browser for this address. Book text, narration and Chinese dictionary meanings stay unchanged.

The live demo narrates all 11 pages with synthetic English speech, automatic turns, speed controls and repeat. It saves no progress. The local examples below keep silent pages for manual practice.

![From recent books to The Night Train, two automatic page turns and a manual ending](docs/media/demo-en.gif)

*Silent screen capture with condensed timing. The train reaches home on page 3. Page 4, “Good night!”, has no narration and stays available by hand.*

## Try the three examples

Extract [source.zip](https://github.com/AndsGo/OpenStoryReader/releases/latest/download/source.zip) and open a terminal in the folder containing pyproject.toml. Use Python 3.11+. The examples need no FFmpeg, OCR or models. No portable Windows ZIP or prebuilt image is available.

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

**Create books** by restarting without `--root src/openstoryreader/examples`. Set a parent PIN and choose an empty folder. MP3 imports need ffprobe. Pages without cues can be turned manually.

**Share at home** by mounting your prepared library with [Docker Compose](docs/guide.md#docker-compose-with-read-only-books). The reader defaults to port 8767 and parent management to 8768.

## Inside the reader

| Return to a story | Follow the narrator |
| --- | --- |
| ![Recent books with saved positions](docs/media/shelf-en.png) | ![The green light page and audio controls](docs/media/reading-en.png) |
| Keep favorites and progress separate for each child. | Split stacked or side-by-side spreads, repeat one page and change playback speed. |

### Story dictation

Open **Pip Sets Sail** in the installed reader and choose **Story dictation → Story · Current page → Start dictation**. Listen and choose a word, arrange letter tiles or type the missing word. Look at the original illustration and the gap in the sentence. Repeated occurrences of the answer are covered on the page. Use **Story · Whole book** for up to ten consecutive questions, with preference for words that change across repeated sentences.

- **Advanced · Full sentence** hides detected text. Type the sentence in order. Case, whitespace and common punctuation are ignored. Keep apostrophes in contractions. The first mismatch gets a position hint and a slower replay. On the second attempt compare your words with the original.
- **Dictation → Story review** on the shelf returns to the same illustration and sentence. Missed, skipped and hinted items remain until answered independently. Full sentences stay in sentence mode. The ordinary word review list stays separate.
- A single sentence with usable page boundaries plays the book track. Multi-sentence pages, missing cues and PDF-only books use local English speech marked **Synthetic narration**. The page number follows reading order. No microphone is needed.

Scans need English OCR. Short, punctuated English sentences work best. Long sentences, digits and uncertain fragments may be skipped. OCR, text order or cue errors can affect masks and playback. If no sentence is available, switch pages or use word dictation. The GitHub Pages preview is for reading only.

### Practice word dictation

In the installed reader, open **The Night Train → Dictation → Whole book**. Choose **Listen and choose**, **Build the word** or **Type the word**. Press **Start dictation** for up to ten different words. You can replay the local synthetic voice at normal or slower speed. For keyboard answers, press Enter to check. Case is ignored.

- Select **Current page** to focus on one illustration. Book and page practice extract English words from the PDF and use local English OCR on scans when available. A dictionary filter removes unfamiliar strings and common credit lines. Some names or OCR errors can remain. Parents should check imported books.
- Save a word with **Word lookup → Add to vocabulary**. Open **Vocabulary → Practice saved words** or choose **Dictation** on the shelf.
- Missed, skipped and hinted words go to **Review mistakes** for this reader. Answer without a hint to clear a word. Review immediately from the results or later from the shelf. This does not change vocabulary mastery.

[Privacy](PRIVACY.md) · Typed answers are checked in the browser. No microphone or external speech service is needed. The GitHub Pages demo is for reading only. The screenshots show v1.4.1.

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

Recording is off by default. A parent can enable temporary recording for everyone in this library in **Devices & PIN**. On the host computer, use [localhost](http://localhost:8766/) or [127.0.0.1](http://127.0.0.1:8766/), click **Record** and approve microphone access. Stop and select **Listen to me** or **Original → My recording**. Ordinary LAN HTTP pages cannot record. The public Pages preview does not use the microphone.

Only the current take is available for playback, up to two minutes. Delete it anytime. Changing page, finishing, leaving or hiding the tab discards it. Only practice counts and their associated metadata sync and enter backups. See [privacy](PRIVACY.md).

### Tap a word and review it later

In the Python or Docker reader, open **The Night Train** and tap **train**. The story pauses while a local English voice reads the word. The card shows Chinese meanings. Use **Word lookup** to pick a word from the page or type one. For image-only pages, choose **Scan page** with English OCR installed.

Choose **＋ Add to vocabulary**, return to the shelf and open **Vocabulary → Start review**. Try to recall the meaning before revealing it. Mark the card **Practice again** to keep it for the next round or **Mastered** to set it aside. Each reader has a separate list that syncs through the family server and travels with database backups.

The [offline dictionary](NOTICE.md#offline-english-dictionary--离线英汉词典) includes common ECDICT entries and inflections. Meanings and synthetic US English pronunciation are independent of sentence context. Unlisted words can still be spoken and saved. The static Pages demo remains a reading preview.

### Make a narrated book

1. In the local Python app unlock parent mode, select a writable library and click **＋ Import book**. Add one PDF and its MP3 together or separately. Check the layout, title, series and audio source. PDF-only books can go straight onto the shelf.
2. Check the detected tools. MP3 import requires ffprobe. In **Settings & models**, select Base.en, click **Download & install** (download and install), then **Save settings** (save). Automatic timing also needs FFmpeg with the Whisper filter. Scans need English OCR.
3. Click **Add & align**. Generate suggestions or mark times manually. Alternatively choose **Add only** to import now and open **Align audio** later.
4. Preview the opening in context, adjust by 0.1 seconds and confirm. Enable automatic preview on page changes to keep listening. The second question in this example starts at about 2.44 seconds.
5. Jump to the next pending page, mark silent or uncertain pages and publish confirmed timings. Save a draft before leaving.

[Processing settings](docs/guide.md#processing-settings) · Only an explicit model download contacts Hugging Face. Books, recordings and profiles stay local. Existing offline models still work.

![Manual timing review for The Night Train, page 2](docs/media/review-en.png)

The [handbook](docs/guide.md) covers device approvals, reading goals, backups and upgrades. Keep a stopped copy of both databases before upgrading.

## Community

[Contribute](CONTRIBUTING.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [Tests and results](docs/acceptance.md) · [Changes](CHANGELOG.md)

Use the [issue templates](.github/ISSUE_TEMPLATE) for public bugs and suggestions. Keep vulnerabilities and family data out of public reports. See [security](SECURITY.md) and [privacy](PRIVACY.md).

Project code uses [AGPL-3.0-only](LICENSE). Check [sample rights](docs/rights.md) and [third-party notices](NOTICE.md) before redistribution. Bring books and audio you have permission to use.
