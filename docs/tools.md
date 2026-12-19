# Offline tools / 离线处理

See [docs/book-format.md](book-format.md) for the shareable book package specification (`.osr.zip` and media-free `.osr-cues.zip`) and `python -m openstoryreader.tools.pack` (`validate` / `export` / `import`).

Use a working copy of the library. Import and publish commands write files. Publishing replaces the selected timing file. Back it up first.

请使用工作副本。入库和发布会写文件，单本发布会替换目标书的时间表，请先备份。

    python -m openstoryreader.tools.narration --root library STORY-0001 generate --model model.bin
    python -m openstoryreader.tools.narration --root library STORY-0001 review
    python -m openstoryreader.tools.narration --root library STORY-0001 publish

Whole-track English alignment needs FFmpeg with the whisper filter, ffprobe and a local compatible model. Windows OCR for scans requires the ocr extra and English OCR support. Review reports/STORY-0001-narration.json before publishing. Set status to confirmed with numeric seconds, unread or unresolved. Only confirmed times are published.

整轨英文转写需支持 whisper 滤镜的 FFmpeg、ffprobe 和本地兼容模型。扫描件识别需要 Windows 英文 OCR 和 ocr 可选依赖。发布前逐页复核 reports 下的报告，确认页填写 confirmed 和 seconds 秒数，未读页填 unread，存疑页填 unresolved。只发布确认时间。

    python -m pip install ".[align]"
    python -m openstoryreader.tools.batch_import --root library --series "My Series"

For clip matching add page-audio.json to each staged folder, mapping routes to relative clip paths. Review reports before rerunning with --publish. Existing published timings are preserved in batch mode.

批量匹配需要在暂存目录放置 page-audio.json，按阅读页路径登记单页音轨相对路径。复核后加 --publish 重跑，批处理保留已发布的时间表。
