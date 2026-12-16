<p align="center"><img src="docs/media/logo.png" width="104" alt="OpenStoryReader"></p>
<h1 align="center">OpenStoryReader</h1>
<p align="center">A local picture-book reader that turns the page with the narrator.</p>
<p align="center"><a href="README.zh-CN.md">简体中文</a> · <a href="docs/guide.md">Handbook</a> · <a href="docs/v1.0.0.md">v1.0.0 notes</a> · <a href="ROADMAP.md">Roadmap</a></p>

Read a PDF on your own computer or home network. Add an MP3, mark where each page begins, and follow the story one page at a time. The interface is in Chinese. No cloud account is required.

**v1.0.0 source candidate.** The planned release includes source and Docker build recipes only. [Release checks](docs/release.md) are pending. Windows packages and container images are excluded.

![From recent books to The Night Train, two automatic page turns and a manual ending](docs/media/demo.gif)

*Silent screen capture with condensed timing. The train reaches home on page 3. Page 4, “Good night!”, has no narration and stays available by hand.*

## Try the three examples

In a new Python 3.11+ virtual environment, run these commands from the project root.

~~~sh
python packaging/prepare.py
python -m pip install .
python -m openstoryreader --root src/openstoryreader/examples
~~~

Open [the reader](http://127.0.0.1:8766). Choose **Paper Harbour · 2 → The Night Train → 开始听读** (play). Watch the red train give way to a green light. Use **下一页** (next) for the last page. Stop the server with Ctrl+C.

| Setup | What you need |
| --- | --- |
| Windows x64 (local build only / 仅本地构建) | Extract the whole ZIP and run StartReader.cmd. Without the VC++ v14 x64 runtime, only the three offline examples open. Progress is not saved in that preview. |
| Household server | [Build locally with Docker Compose](docs/guide.md#docker-compose-with-read-only-books). The reading library is read-only. The parent portal defaults to the host loopback address. |
| Your own library | Restart without the sample path and `--root`. Choose an empty folder, set a parent PIN and import a PDF. MP3 import needs ffprobe. |

## Inside the reader

| Return to a story | Follow the narrator |
| --- | --- |
| ![Recent books with saved positions](docs/media/shelf.png) | ![The green light page and audio controls](docs/media/reading.png) |
| Keep favorites and progress separate for each child. | Split stacked or side-by-side spreads, repeat one page and change playback speed. |

### Make a narrated book

Import a matching PDF and MP3 into a writable library. Open **智能对齐** (alignment). Set the times manually or configure [OCR and transcription](docs/guide.md#processing-settings) for suggested times. Preview each opening, mark silent pages and publish the confirmed cues. The example below marks the second question at 2.44 seconds.

![Manual timing review for The Night Train, page 2](docs/media/review.png)

The [handbook](docs/guide.md) covers device approvals, reading goals, backups and upgrades. Keep a stopped copy of both databases before upgrading.

## Community

[Contribute](CONTRIBUTING.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [Tests and results](docs/acceptance.md) · [Changes](CHANGELOG.md)

Use the [issue templates](.github/ISSUE_TEMPLATE) for public bugs and suggestions. Keep vulnerabilities and family data out of public reports. See [security](SECURITY.md) and [privacy](PRIVACY.md).

Project code uses [AGPL-3.0-only](LICENSE). Check [sample rights](docs/rights.md) and [third-party notices](NOTICE.md) before redistribution. Bring books and audio you have permission to use.
