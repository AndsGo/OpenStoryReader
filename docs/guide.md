# OpenStoryReader handbook

[简体中文](../README.zh-CN.md) · [Acceptance report](acceptance.md) · [Release notes](../CHANGELOG.md)

Read local PDF picture books with optional MP3 narration and synchronized page turns. The web interface supports search, single pages, horizontal and vertical spreads, explicit reading order and manual pages. No account or hosted service is required.

**Language** · The interface defaults to English. Select **简体中文** on the shelf or during first setup. The page reloads and remembers your choice in this browser for this address. Book text, narration and Chinese dictionary meanings stay unchanged.

## 1.6.0 source installation

Use Python for a single PC or Compose for a persistent household server. Start with the three demos, set a parent PIN and test a private backup before upgrading. Keep the previous application and a stopped copy of both databases. Reinstall the package or rebuild the image to get the local eSpeak NG engine (x64 or ARM64 Windows, macOS or glibc Linux). Keep your existing volumes and library path. The first learning sync adds missing vocabulary, practice, dictation and story review tables. Restoring a pre-1.6 backup clears story review. See [story dictation](../README.md#story-dictation). Backups from before 1.5 restore an empty dictation history. See [word dictation](../README.md#practice-word-dictation). Pre-1.3 backups restore empty practice history. Recording permission is separate from learning backups. See [practice](../README.md#practice-one-page-aloud). Restoring a pre-1.2 backup restores an empty word list. See [word cards](../README.md#tap-a-word-and-review-it-later). For rollback stop all services and restore the matching application and data together.

[Privacy](../PRIVACY.md) · [Security](../SECURITY.md) · [Credits and third-party terms](../NOTICE.md) · [Contributing](../CONTRIBUTING.md) · [Release checks](release.md) · [Changes](../CHANGELOG.md)

Verify downloaded artifacts against SHA256SUMS from a trusted channel. These local packages are unsigned. The official build embeds a reviewed project source ZIP linked from the footer. For a custom build run `python packaging/prepare.py` before building. Keep the source inventory current. Docker Compose checks both TCP listeners and restarts the service unless explicitly stopped. Use `docker compose ps` for health and open both pages to verify sign-in.

## Parent PIN and child mode

1. On the local management URL, set a separate 6–12 digit PIN before handing over the device. Existing users click **Set parent PIN**. The first local user sets it. No default PIN is provided. Keep the family password separate. Child mode allows reading, listening, favorites, reports and progress sync.
2. **Unlock parent mode** enables profile management, migration, goals, database and library tools for a ten-minute tab session. Five wrong guesses trigger a 60-second cooldown. **Child mode** revokes all parent sessions. Changing the PIN invalidates old sessions too. Lock before leaving.
3. Run local and family services against the same data directory and library identity. In **Devices & PIN**, enable approval before connecting new browsers. Refresh the device list, match the ten-character code and choose one reader, all readers or no learning access. Tap **Check again** on the waiting device. Review existing grants separately. Checks apply on the next request and cannot erase previously displayed data.
4. For compatibility new browsers initially get all readers unless approval is enabled. Clearing site storage or switching origins creates a new device. Enable approval to enforce restrictions. Grants apply per library to server learning profiles. Family credentials still allow media access and legacy browser data stays on its device. Use trusted networks only. Use the separate host-only Docker portal for PIN and device administration.
5. The separate access.sqlite3 stores salted PIN hashes, session hashes and grants. Learning restores do not replace it. For a forgotten PIN, an OS administrator can stop all services, move this file to safe storage, restart only the local service, configure PIN and approval, then restart sharing and reauthorize devices. Keep learning.sqlite3 in place. Anyone with filesystem control can reset access.

## Parent dashboard and learning plans

1. Select a reader on the local shelf. Open **Parent dashboard → Daily reading goals** to set daily pages and/or listening minutes. Zero disables a target. Both enabled targets must be met. Changes apply from today and preserve previous days. The family reading endpoint offers **Reading plan** for viewing only.
2. Each device uses its local date. Each page of each book counts once per day, including covers. Replays add listening time. A reading streak ends today or yesterday if today is still empty, regardless of goal completion. Browse months and select a date for a Monday–Sunday report of reading days, goal days, daily pages summed and listening time. Reopen the panel to refresh.
3. The first load adds tables to v0.6 without replacing profiles, progress, favorites or totals. Legacy dates count toward streaks and reading days. Missing daily pages, minutes and goal results are not inferred. Upgrade both servers and refresh clients.
4. Use **Back up and restore learning data → Download backup** locally to download an unencrypted SQLite snapshot across all libraries, excluding books, audio and settings. Keep it private. Before restoring, exit reading and sync every device. Select your own trusted v0.6 through v1.0 database, review counts and confirm full replacement. A snapshot is saved under backups beside the database before replacement. Use the same workflow to undo. Refresh all devices afterwards. Requires Python with SQLite serialize/deserialize support. Stop services before manual file copies.

## Reader profiles and practice

- Use **Profiles** to create, rename or delete nicknames. Switch readers with **Reader**. At least one profile remains. Only unlocked parents can manage profiles.
- **Recent** and **Favorites** span all levels. Toggle the star on a reading page. Reopening restores the page, audio position, auto-turn preference and reader speed, but playback requires a tap. **Restart** restarts without clearing history.
- Choose 0.5, 0.75, 1, 1.25, 1.5 or 2 times speed. **Repeat page** repeats from the current cue to the next timed page or the end of the recording. Turn the page to exit. Untimed pages cannot loop.
- **Reading stats** counts local days with opens or listening, distinct books and pages, favorites, books with every page viewed (including covers), and estimated playback time including repetition. Pauses and seeks do not add listening time.

## Family sync and v0.5 migration

1. Start the local and family readers under the same OS user with the same library. Connect phones and tablets to that family server. Select the same reader to continue. Each device remembers its own selection. Family browsers can use permitted readers.
2. Server SQLite stores profiles, speed, progress, favorites, recents and statistics. Playback checkpoints run about every 3 seconds and on turns, pause and exit. The shelf polls every 4 seconds or use **Sync now**. Return to the shelf and wait for **Synced** before changing devices. Transient failures retry while the page stays open. Closing before acknowledgement may lose pending edits. Conflicting updates preserve the newer server position and merge viewed pages and listening increments. Reopen the book to resume.
3. On the original browser, origin, port and library, unlock locally and click **Import old records**, preview names and book counts, then confirm. The original browser copy stays intact. To change origins, run this version at the old address and use **Profiles → Export legacy data** or **Export old records** on shared browsers, then **Import legacy JSON** on the destination. Keep that file private. This exports legacy data only. Identical batches import once. Name collisions create separate numbered profiles. Never clear the old site before migration.
4. Default location is `~/.openstoryreader/learning.sqlite3` on the server. OSR_DATA_DIR can select another local directory. Library paths separate records. Set OSR_LIBRARY_ID to the original path to preserve identity after moving. Stop all processes using the database before copying it for backup. Back up books separately. Avoid cloud-synced database folders.
5. Compose uses a named learning volume for /data/learning.sqlite3 alongside the read-only library. Keep the Compose project name and library ID stable. Ordinary down preserves data. Removing the volume destroys it. Native and container databases are separate by default. Use one deployment for all devices. Keep learning data on trusted networks only.


## Story activities

Choose **Story activities** in the reader. Switch freely between comprehension, discussion and spoken English. Page changes follow the same single-page order and update normal reading progress. Close the activity and use **Resume** to resume narration.

- Only fixed choices and word order are checked. **Find evidence** prompts the reader to compare pages, summarize or imagine an ending. Ask what evidence supports the idea.
- Discuss with a partner and use **Give me a hint** for a sentence frame or model. No chat service, text entry or audio capture. The separate read-aloud feature retains its permission checks.
- Imported pages use color, number and action patterns or a restricted word list. Pages without a match show open prompts. For scans, use **Word lookup → Scan page** for local English OCR first. OCR errors, reading order and ambiguous words can affect the questions. Switch to discussion if needed.
- Review imported pictures, text and audio for suitability. The reader does not moderate source books. The static Pages preview remains unchanged.

## Family HTTPS recording

Replace 192.168.1.20 with the computer's private IPv4 address. Reserve that address on your home router if possible. Restrict firewall access to trusted home devices. Never forward ports to the public internet. Plain LAN HTTP exposes Basic credentials and cannot record on mobile devices.

### 1. Certificates

If you have a trusted PEM chain covering the exact hostname or IP and its unencrypted key, go to step 2. Otherwise activate your virtual environment in the project directory. Choose a new private directory outside the project, library and cloud storage.

~~~sh
python packaging/prepare.py
python -m pip install ".[tls]"
python -m openstoryreader.lan_cert 192.168.1.20 ~/osr-home
~~~

The tool issues a one-year reader.pem and unencrypted reader.key plus home-ca.crt. It never writes the CA signing key, changes system trust or replaces an existing folder. Record the printed SHA-256 fingerprint. **Transfer only home-ca.crt. Keep reader.key private.** Restrict directory permissions, including on Windows. A trusted root affects device-wide trust. Only install a verified root you created.

### 2. Choose a deployment

**Python** — Set a parent PIN and require device approval in the local app for this library. Keep the same library and data paths. Stop the old shared reader. From your home directory, run the following or use absolute certificate paths. Enter a unique family password of at least 12 characters when prompted.

~~~sh
python -m openstoryreader --share --root "/absolute/library/path" --port 8767 --tls-cert osr-home/reader.pem --tls-key osr-home/reader.key
~~~

**Docker** — Configure family-password.txt and the local parent portal as described below. Retain the Compose project, volumes and library identity. Add the following to .env. Substitute your own paths. On Linux grant read access to container UID 10001 for the two files without making the key world-readable.

~~~ini
OSR_BIND=192.168.1.20
OSR_PORT=8767
OSR_TLS_CERT=/home/me/osr-home/reader.pem
OSR_TLS_KEY=/home/me/osr-home/reader.key
COMPOSE_FILE=compose.yaml:compose.https.yaml
~~~

On Windows separate the two COMPOSE_FILE names with a semicolon. Alternatively omit COMPOSE_FILE and always supply both files explicitly. Starting only the base file would revert to HTTP.

~~~sh
docker compose -f compose.yaml -f compose.https.yaml up -d --build
~~~

Only the reading port uses TLS. Keep the parent portal on http://127.0.0.1:8768 on the host. Both deployment methods require a matching key and certificate. Failure to load either stops startup. The HTTPS listener does not accept HTTP.

### 3. Phones and tablets

1. Transfer home-ca.crt through a trusted channel and verify its identity and fingerprint. Install the profile on iPhone or iPad and enable full trust under Settings → General → About → Certificate Trust Settings as described by [Apple](https://support.apple.com/en-us/102390). On Android look for Install a certificate → CA certificate in Settings. Follow [Google's instructions](https://support.google.com/pixelphone/answer/2844832?hl=en) or your manufacturer's equivalent.
2. Use Safari or Chrome on the same home Wi-Fi. Open https://192.168.1.20:8767 and verify there is no certificate warning before signing in as family. **Do not bypass certificate warnings.** HTTPS has separate browser storage. Check the new device code, approve the device again and select the original profile. The server retains reading and practice history.
3. Enable temporary recording in **Devices & PIN** on the parent screen. Open The Night Train → Read aloud → Record and grant site and OS microphone permission. Stop and tap **Listen to me** or **Original → My recording**. If automatic playback is restricted, tap **Listen to me**. Finish syncs only a count with its date, book, page and profile.
4. Check the [secure context requirement](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia), browser support, clock and parental permission. Managed devices may block CA installation. If the address changes, the certificate expires or the key leaks, remove the old trust, issue a fresh set in a new directory, replace the server files, restart and verify trust again. Remove the root and revoke microphone permission when no longer needed.

## Family access and mobile reading

The following legacy HTTP option is for reading without mobile recording. Prefer the HTTPS setup above.

Run Family.cmd on a trusted home network, enter an unquoted root containing books/ and a unique random password of at least 12 characters. Alternatively run one of these commands and enter the password when prompted.

    OpenStoryReader.exe --share --root "my-library" --port 8767
    python -m openstoryreader --share --root "my-library" --port 8767

Use the computer's private LAN address on the same Wi-Fi, e.g. http://192.168.1.20:8767 with username family. Swipe left for next and right for previous. Portrait, landscape, pinch zoom and buttons are available. The family process accepts authenticated learning updates but rejects media and environment changes. Restart it after changing the library. Close its console to stop.

HTTP Basic credentials and books travel unencrypted. Use a private browser window and close it afterwards. Never expose to the public internet or forward ports. The native share listens on all IPv4 interfaces, checks the direct peer for a private address and cannot identify clients behind a proxy. Limit firewall access to trusted networks.

## Docker Compose with read-only books

Create family-password.txt in the checkout with one random password of at least 12 characters (UTF-8, keep private). The default binds only to http://127.0.0.1:8767 and serves the three demos. Log in as family.

    docker compose up -d --build

### Docker parent portal

- On the Docker host open [Family management](http://127.0.0.1:8768). Sign in as family with the same family password. Before sharing, click **Set parent PIN** and enter a distinct 6–12 digit PIN twice, or unlock with the existing PIN. Locked portals cannot load profiles. Click **Lock dashboard** when finished.
- Add or edit readers under **Profiles**. Enable new browser approval in **Devices & PIN** before opening the reading port (default 8767) on a child device. Refresh devices, match its code and assign a reader. Tap **Check again** on the child device. Review previous grants separately. Select a reader and set goals under **Parent dashboard → Daily reading goals**.
- Download a learning snapshot via **Parent dashboard → Back up and restore learning data**. Sync and exit reading on all devices before restoring. Choose a trusted SQLite file, review counts, confirm full replacement and refresh clients. The rollback snapshot lives under /data/backups. Copy it out with the command below and use the same upload form. PIN and grants survive restores. Reassign devices if a profile no longer exists.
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
3. Click **Import book** and drop or select one PDF and optionally one MP3 (ffprobe required, 512 MiB per request). Set title, series, optional level and narration source. New books default to English.
4. Check the estimated reading page count. Auto mode uses aspect ratio, gutter and content on both sides per sheet, including mixed layouts. Full-bleed art and whitespace can mislead it. Override the whole book before saving if needed. Default order is left to right or top to bottom. Use a package for custom order.
5. Identical PDF bytes are blocked by SHA-256 even after renaming. Different PDFs with the same series and title prompt for confirmation. Imports get a LOCAL ID. Open a book and click **Edit book** to update title, series or level immediately.
6. Open an imported audio book to align it in the browser. The [offline tools](tools.md) remain available.

## Processing settings

Adding an MP3 checks ffprobe, the FFmpeg Whisper filter, selected model and OCR. Auto layout checks each reading page for English words. Picture-only pages may also be flagged. Manual timing skips OCR and transcription.

In Settings & models choose Base.en (141 MiB, recommended) or Tiny.en (74 MiB, faster). Keep the server running while downloading. Reopen settings to see progress. After verification select the model and save. Models go in ~/.openstoryreader/models/. Retry failed transfers. Existing files are preserved. Move conflicting files aside before retrying or use the offline setup below.

Open **Processing settings** for OS, CPU, RAM, GPU inventory, PyMuPDF, FFmpeg, ffprobe, the whisper filter and English OCR availability. Reading needs no OCR, GPU or model. Defaults are automatic OCR and CPU transcription.

- Auto prefers Windows English OCR when available and falls back to PyMuPDF's Tesseract. For Windows, Linux or macOS put [eng.traineddata](https://github.com/tesseract-ocr/tessdata_fast/blob/main/eng.traineddata) in `~/.openstoryreader/tessdata/` or set TESSDATA_PREFIX to its directory. OCR only runs on pages without English words.
- Keep the default `~/.openstoryreader/whisper.bin` or add trusted [GGML models](https://huggingface.co/ggerganov/whisper.cpp/tree/main) to `~/.openstoryreader/models/` and refresh. Header checks only filter the list. Test a model to verify it works. --model overrides the startup selection for that run.
- Choose CPU or GPU. **Test OCR & transcription** runs a four-page scan and a six-second recording from the demos and shows text, elapsed times and actual backend. GPU inventory is advisory. Saving GPU mode requires a real sample run and a confirmed GPU backend in FFmpeg logs. Use CPU if verification fails.
- **Save settings** persists preferences in `~/.openstoryreader/processing.json` for subsequent web jobs. Models and language data are external. OSR_TEST_GPU=1 enables optional local tests requiring GPU, ggml-tiny.en.bin and Tesseract.

## Align and publish in the browser

After local setup, the whole workflow runs in the reader. Import the sample PDF and MP3 into your own library to try it. Bundled demos are read-only.

- Install ffprobe and FFmpeg with the whisper filter (check `ffmpeg -hide_banner -filters`). Place an English-capable whisper.cpp GGML model at `~/.openstoryreader/whisper.bin` or start with `python -m openstoryreader --model "path/to/model.bin"`. The application does not bundle or automatically download models. For the Windows OCR option install Windows English OCR and `python -m pip install ".[ocr]"`. Manual marking needs no model. Publishing requires ffprobe.
- Open a narrated English book and click **Align audio → Generate cues**. Each reading page uses embedded text or the selected OCR engine if no English words are found. Word times are estimated from subtitle segments and nearby pauses. Repetition, short phrases and noise may yield missing or inaccurate suggestions. One job runs at a time. Keep the server running even if you close the dialog.
- Compare the page and transcript. Preview 1.5 seconds before to 4 seconds after each onset. Capture playback position, type seconds or adjust by 0.1 s. Confirm, mark unread or flag uncertainty. Save the draft (**Save draft**) before leaving.
- **Publish cues** publishes confirmed times only. At least one is required, strictly increasing and within the recording. Other pages remain manually accessible. Review existing cues directly or regenerate. Previous timing files are backed up in reports/ before replacement. Discarding a draft leaves published timings intact. Keep reports private as they contain text excerpts.
- Set OSR_TEST_MODEL to a local model path to enable the optional Windows OCR and Whisper browser test.
- For the Windows alignment regression, set OSR_TEST_MODEL to the Base.en file (whisper.bin). Tiny.en produced an early final cue in The Night Train. Listen to the original before publishing suggested times.

Open http://127.0.0.1:8766 and select a level and book. Click **Play narration** to play. **Next** advances manually. Visiting an untimed page manually turns off synchronization. Check **Auto-turn** to rejoin playback. Stop the server with Ctrl+C. Windows users can also run start.cmd after installing dependencies.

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
