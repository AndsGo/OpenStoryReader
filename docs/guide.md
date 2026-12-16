# OpenStoryReader handbook

If the VC++ runtime is missing, StartReader.cmd opens ReadSamples.html in the default browser. This offline preview supports the three included titles, audio and page turns only. It does not save progress.

Windows x64 requires the system [VC++ v14 runtime](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist). Build Docker locally from the recipe. No image is offered for redistribution. Edition 2 reuses demo IDs, so prior demo progress may carry over.

[简体中文](../README.zh-CN.md) · [Acceptance report](acceptance.md) · [Release notes](v1.0.0.md)

Read local PDF picture books with optional MP3 narration and synchronized page turns. The Chinese-language web interface supports search, single pages, horizontal and vertical spreads, explicit reading order and manual pages. No account or hosted service is required.

## Release 1.0

Read [sample provenance](rights.md) and [private reporting](../SECURITY.md). Public release is on hold pending rights confirmation, a monitored contact and trusted signing. Package source.zip and upstream-source.zip together. Run `python packaging/upstream.py --download` to prepare the latter. See [release checks](release.md).

Choose the Windows ZIP for a single PC or Compose for a persistent household server. Start with the three demos, set a parent PIN and test a private backup before upgrading. Keep the previous application and a stopped copy of both databases. The 0.9 schema and volume layout are unchanged. For rollback stop all services and restore the matching application and data together.

[Privacy](../PRIVACY.md) · [Security](../SECURITY.md) · [Credits and third-party terms](../NOTICE.md) · [Contributing](../CONTRIBUTING.md) · [Release checks](release.md) · [Changes](../CHANGELOG.md)

Verify downloaded artifacts against SHA256SUMS from a trusted channel. These local packages are unsigned. The official build embeds a reviewed project source ZIP linked from the footer. For a custom build run `python packaging/prepare.py` before building. Keep the source inventory current. Docker Compose checks both TCP listeners and restarts the service unless explicitly stopped. Use `docker compose ps` for health and open both pages to verify sign-in.

## Parent PIN and child mode

1. On the local management URL, set a separate 6–12 digit PIN before handing over the device. Existing users click **设置家长 PIN**. The first local user sets it. No default PIN is provided. Keep the family password separate. Child mode allows reading, listening, favorites, reports and progress sync.
2. **家长解锁** enables profile management, migration, goals, database and library tools for a ten-minute tab session. Five wrong guesses trigger a 60-second cooldown. **进入儿童模式** revokes all parent sessions. Changing the PIN invalidates old sessions too. Lock before leaving.
3. Run local and family services against the same data directory and library identity. In **设备与 PIN**, enable approval before connecting new browsers. Refresh the device list, match the ten-character code and choose one reader, all readers or no learning access. Tap **重新检查** on the waiting device. Review existing grants separately. Checks apply on the next request and cannot erase previously displayed data.
4. For compatibility new browsers initially get all readers unless approval is enabled. Clearing site storage or switching origins creates a new device. Enable approval to enforce restrictions. Grants apply per library to server learning profiles. Family credentials still allow media access and legacy browser data stays on its device. Use trusted networks only. Use the separate host-only Docker portal for PIN and device administration.
5. The separate access.sqlite3 stores salted PIN hashes, session hashes and grants. Learning restores do not replace it. For a forgotten PIN, an OS administrator can stop all services, move this file to safe storage, restart only the local service, configure PIN and approval, then restart sharing and reauthorize devices. Keep learning.sqlite3 in place. Anyone with filesystem control can reset access.

## Parent dashboard and learning plans

1. Select a reader on the local shelf. Open **家长管理 → 每日阅读目标** to set daily pages and/or listening minutes. Zero disables a target. Both enabled targets must be met. Changes apply from today and preserve previous days. The family reading endpoint offers **学习计划** for viewing only.
2. Each device uses its local date. Each page of each book counts once per day, including covers. Replays add listening time. A reading streak ends today or yesterday if today is still empty, regardless of goal completion. Browse months and select a date for a Monday–Sunday report of reading days, goal days, daily pages summed and listening time. Reopen the panel to refresh.
3. The first load adds tables to v0.6 without replacing profiles, progress, favorites or totals. Legacy dates count toward streaks and reading days. Missing daily pages, minutes and goal results are not inferred. Upgrade both servers and refresh clients.
4. Use **学习数据库备份与恢复 → 下载备份** locally to download an unencrypted SQLite snapshot across all libraries, excluding books, audio and settings. Keep it private. Before restoring, exit reading and sync every device. Select your own trusted v0.6 through v1.0 database, review counts and confirm full replacement. A snapshot is saved under backups beside the database before replacement. Use the same workflow to undo. Refresh all devices afterwards. Requires Python with SQLite serialize/deserialize support. Stop services before manual file copies.

## Reader profiles and practice

- Use **管理档案** to create, rename or delete nicknames. Switch readers with **读者**. At least one profile remains. Only unlocked parents can manage profiles.
- **最近阅读** and **我的收藏** span all levels. Toggle the star on a reading page. Reopening restores the page, audio position, auto-turn preference and reader speed, but playback requires a tap. **从头读** restarts without clearing history.
- Choose 0.5, 0.75, 1, 1.25, 1.5 or 2 times speed. **单页循环** repeats from the current cue to the next timed page or the end of the recording. Turn the page to exit. Untimed pages cannot loop.
- **阅读统计** counts local days with opens or listening, distinct books and pages, favorites, books with every page viewed (including covers), and estimated playback time including repetition. Pauses and seeks do not add listening time.

## Family sync and v0.5 migration

1. Start the local and family readers under the same OS user with the same library. Connect phones and tablets to that family server. Select the same reader to continue. Each device remembers its own selection. Family browsers can use permitted readers.
2. Server SQLite stores profiles, speed, progress, favorites, recents and statistics. Playback checkpoints run about every 3 seconds and on turns, pause and exit. The shelf polls every 4 seconds or use **同步记录**. Return to the shelf and wait for **已同步** before changing devices. Transient failures retry while the page stays open. Closing before acknowledgement may lose pending edits. Conflicting updates preserve the newer server position and merge viewed pages and listening increments. Reopen the book to resume.
3. On the original browser, origin, port and library, unlock locally and click **迁移本机旧记录**, preview names and book counts, then confirm. The original browser copy stays intact. To change origins, run this version at the old address and use **管理档案 → 导出旧版记录** or **导出本机旧记录** on shared browsers, then **导入旧版 JSON** on the destination. Keep that file private. This exports legacy data only. Identical batches import once. Name collisions create separate numbered profiles. Never clear the old site before migration.
4. Default location is `~/.openstoryreader/learning.sqlite3` on the server. OSR_DATA_DIR can select another local directory. Library paths separate records. Set OSR_LIBRARY_ID to the original path to preserve identity after moving. Stop all processes using the database before copying it for backup. Back up books separately. Avoid cloud-synced database folders.
5. Compose uses a named learning volume for /data/learning.sqlite3 alongside the read-only library. Keep the Compose project name and library ID stable. Ordinary down preserves data. Removing the volume destroys it. Native and container databases are separate by default. Use one deployment for all devices. Keep learning data on trusted networks only.


## Windows portable edition

Extract the entire OpenStoryReader-1.0.0-win-x64.zip including _internal. Double-click StartReader.cmd to check for the three required VC++ DLLs before starting. If any are missing, install the Microsoft x64 runtime linked above. OpenStoryReader.exe opens the local management UI on port 8766. Close its console to stop. Reading, MP3 playback and existing cues need no installed Python, FFmpeg or models. Audio imports and publication require ffprobe. For alignment supply FFmpeg, model and OCR data separately. The portable build uses Tesseract. Use the source installation with the ocr extra for WinRT OCR.

## Family access and mobile reading

Run Family.cmd on a trusted home network, enter an unquoted root containing books/ and a unique random password of at least 12 characters. Alternatively run one of these commands and enter the password when prompted.

    OpenStoryReader.exe --share --root "my-library" --port 8767
    python -m openstoryreader --share --root "my-library" --port 8767

Use the computer's private LAN address on the same Wi-Fi, e.g. http://192.168.1.20:8767 with username family. Swipe left for next and right for previous. Portrait, landscape, pinch zoom and buttons are available. The family process accepts authenticated learning updates but rejects media and environment changes. Restart it after changing the library. Close its console to stop.

HTTP Basic credentials and books travel unencrypted. Use a private browser window and close it afterwards. Never expose to the public internet or forward ports. The native share listens on all IPv4 interfaces, checks the direct peer for a private address and cannot identify clients behind a proxy. Limit firewall access to trusted networks.

## Docker Compose with read-only books

Create family-password.txt in the checkout with one random password of at least 12 characters (UTF-8, keep private). The default binds only to http://127.0.0.1:8767 and serves the three demos. Log in as family.

    docker compose up -d --build

### Docker parent portal

- On the Docker host open [Family management](http://127.0.0.1:8768). Sign in as family with the same family password. Before sharing, click **设置家长 PIN** and enter a distinct 6–12 digit PIN twice, or unlock with the existing PIN. Locked portals cannot load profiles. Click **锁定管理页** when finished.
- Add or edit readers under **管理档案**. Enable new browser approval in **设备与 PIN** before opening the reading port (default 8767) on a child device. Refresh devices, match its code and assign a reader. Tap **重新检查** on the child device. Review previous grants separately. Select a reader and set goals under **家长管理 → 每日阅读目标**.
- Download a learning snapshot via **家长管理 → 学习数据库备份与恢复**. Sync and exit reading on all devices before restoring. Choose a trusted SQLite file, review counts, confirm full replacement and refresh clients. The rollback snapshot lives under /data/backups. Copy it out with the command below and use the same upload form. PIN and grants survive restores. Reassign devices if a profile no longer exists.
- One container shares the original learning volume and read-only library across both listeners. Keep the Compose project name, volume, library path and OSR_LIBRARY_ID stable on upgrades. Stop with docker compose down without -v. Learning backups exclude /data/access.sqlite3.
- Only the reader follows OSR_BIND. The portal maps to host loopback only. Set OSR_PARENT_PORT=18768 in .env for a port conflict. For remote hosts use SSH forwarding to loopback. Avoid public exposure or untrusted peers on the container network. When running the image manually add --parent-port 8768 and publish it on host loopback only.

    docker compose cp reader:/data/backups ./learning-backups

### Library and network

For a custom shelf put OSR_LIBRARY=/path/to/library in .env, pointing to the parent of books/. UID 10001 needs read access. To explicitly share, set OSR_BIND to the host's private LAN IPv4 address and optionally OSR_PORT=8767. Run compose up again. Only the host address applies, ignore container-internal addresses. Book editing and AI processing stay outside the container.

Build the Windows ZIP in an isolated x64 environment with `python -m pip install ".[pack]"` and `.\packaging\build.ps1`.

## Run locally

Use Python 3.11+ in an activated virtual environment. From this checkout run

    python packaging/prepare.py
    python -m pip install .
    python -m openstoryreader

## Manage your library

1. Open http://127.0.0.1:8766 and select a folder containing books/ or an empty folder to initialize. Paste an absolute path if the native Tk picker is unavailable. You can also try the read-only demos.
2. The selection persists in ~/.openstoryreader/library.json. Use the top-right switcher to change the library for all tabs. An explicit --root overrides startup selection.
3. Click **导入绘本** and drop or select one PDF and optionally one MP3 (ffprobe required, 512 MiB per request). Set title, series, optional level and narration source. New books default to English.
4. Check the estimated reading page count. Auto mode uses aspect ratio, gutter and content on both sides per sheet, including mixed layouts. Full-bleed art and whitespace can mislead it. Override the whole book before saving if needed. Default order is left to right or top to bottom. Use a package for custom order.
5. Identical PDF bytes are blocked by SHA-256 even after renaming. Different PDFs with the same series and title prompt for confirmation. Imports get a LOCAL ID. Open a book and click **编辑书目** to update title, series or level immediately.
6. Open an imported audio book to align it in the browser. The [offline tools](tools.md) remain available.

## Processing settings

Open **处理环境** for OS, CPU, RAM, GPU inventory, PyMuPDF, FFmpeg, ffprobe, the whisper filter and English OCR availability. Reading needs no OCR, GPU or model. Defaults are automatic OCR and CPU transcription.

- Auto prefers Windows English OCR when available and falls back to PyMuPDF's Tesseract. For Windows, Linux or macOS put [eng.traineddata](https://github.com/tesseract-ocr/tessdata_fast/blob/main/eng.traineddata) in `~/.openstoryreader/tessdata/` or set TESSDATA_PREFIX to its directory. OCR only runs on pages without English words.
- Keep the default `~/.openstoryreader/whisper.bin` or add trusted [GGML models](https://huggingface.co/ggerganov/whisper.cpp/tree/main) to `~/.openstoryreader/models/` and refresh. Header checks only filter the list. Test a model to verify it works. --model overrides the startup selection for that run.
- Choose CPU or GPU. **测试识别与转写** runs a four-page scan and a six-second recording from the demos and shows text, elapsed times and actual backend. GPU inventory is advisory. Saving GPU mode requires a real sample run and a confirmed GPU backend in FFmpeg logs. Use CPU if verification fails.
- **保存设置** persists preferences in `~/.openstoryreader/processing.json` for subsequent web jobs. Models and language data are external. OSR_TEST_GPU=1 enables optional local tests requiring GPU, ggml-tiny.en.bin and Tesseract.

## Align and publish in the browser

After local setup, the whole workflow runs in the reader. Import the sample PDF and MP3 into your own library to try it. Bundled demos are read-only.

- Install ffprobe and FFmpeg with the whisper filter (check `ffmpeg -hide_banner -filters`). Place an English-capable whisper.cpp GGML model at `~/.openstoryreader/whisper.bin` or start with `python -m openstoryreader --model "path/to/model.bin"`. The application does not bundle or automatically download models. For the Windows OCR option install Windows English OCR and `python -m pip install ".[ocr]"`. Manual marking needs no model. Publishing requires ffprobe.
- Open a narrated English book and click **智能对齐 → 生成候选时间**. Each reading page uses embedded text or the selected OCR engine if no English words are found. Word times are estimated from subtitle segments and nearby pauses. Repetition, short phrases and noise may yield missing or inaccurate suggestions. One job runs at a time. Keep the server running even if you close the dialog.
- Compare the page and transcript. Preview 1.5 seconds before to 4 seconds after each onset. Capture playback position, type seconds or adjust by 0.1 s. Confirm, mark unread or flag uncertainty. Save the draft (**保存草稿**) before leaving.
- **发布翻页** publishes confirmed times only. At least one is required, strictly increasing and within the recording. Other pages remain manually accessible. Review existing cues directly or regenerate. Previous timing files are backed up in reports/ before replacement. Discarding a draft leaves published timings intact. Keep reports private as they contain text excerpts.
- Set OSR_TEST_MODEL to a local model path to enable the optional Windows OCR and Whisper browser test.
- For the Windows alignment regression, set OSR_TEST_MODEL to the Base.en file (whisper.bin). Tiny.en produced an early final cue in The Night Train. Listen to the original before publishing suggested times.

Open http://127.0.0.1:8766 and select a level and book. Click **开始听读** to play. **下一页** advances manually. Visiting an untimed page manually turns off synchronization. Check **自动翻页** to rejoin playback. Stop the server with Ctrl+C. Windows users can also run start.cmd after installing dependencies.

The read-only demo library contains three original demos in [examples](../src/openstoryreader/examples/books). Pip Sets Sail and The Night Train use eSpeak NG synthetic English narration. Lantern Steps is PDF-only.

## Your library

    openstoryreader --root "/path/to/library" --port 8766

Pass the directory containing books/, with one folder per ID. The reader binds to loopback and scans at startup. Restart after external changes. Large collections may take time to validate. Use trusted local files only. Keep personal libraries outside the checkout.

Copy the [PDF-only example](../src/openstoryreader/examples/books/DEMO-0003) to library/inbox/my-book, replace book.pdf and edit book.json. Use a unique ID such as STORY-0001. Set layout to single, horizontal or vertical. For narration add narration.mp3 and set audioSource to original, video or synthetic. Audio import needs ffprobe on PATH.

    python -m openstoryreader.tools.import_book --root library my-book --check
    python -m openstoryreader.tools.import_book --root library my-book

Optional page-cues.json records SHA-256 digests of both files and route-to-seconds mappings. PDF numbering starts at 1. Part 0 is left or top, part 1 right or bottom. Override individual layouts with pageLayouts and list every route once in readingOrder for custom order. Missing times allow manual viewing.

## Development

    python packaging/prepare.py
    python -m pip install -e ".[dev]"
    python -m playwright install chromium
    python -m unittest discover -s tests -v

Install FFmpeg including ffprobe for the tests. Set OSR_BROWSER=msedge to use installed Edge. See [offline tools](tools.md) for optional alignment dependencies. The reader, package validation, page rendering, browser UI and offline tools live under src/openstoryreader. Public tests need only the packaged demos.

## License

[AGPL-3.0-only](../LICENSE) for project code. See [sample provenance and permission record](rights.md) before redistributing samples. External books, recordings, models and dependencies retain their own terms. No external library is bundled.
