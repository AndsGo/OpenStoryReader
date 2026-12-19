# OpenStoryReader Book Package Specification (v1) / 绘本包格式规范

OpenStoryReader stores each book in a self-contained 4-file folder so libraries are easy to inspect, back up and share.

OpenStoryReader 采用极简的 4 文件书包结构，便于备份、校验与社区分享。

## 1. Two Shareable Archive Types / 两种分享包形态

| Archive | Contents | Recommended use |
|---|---|---|
| **Full book package (`.osr.zip`)** | `book.json`, `book.pdf`, optional `narration.mp3`, optional `page-cues.json` | Open-licensed (CC-BY / CC0), public-domain, or original self-created books. Always include `license` and creator attribution. |
| **Media-free timing recipe (`.osr-cues.zip`)** | `book.json` + `page-cues.json` only (no PDF or MP3) | Sharing page-turn timings and spread/reading-order layouts without redistributing copyrighted media. Matches the recipient's own files by `pdfSha256` and `audioSha256`. |

Inside a ZIP archive, books live either at `books/<BOOK_ID>/...` (recommended, supports single or multi-book packs) or at the archive root (`book.json`, `book.pdf`, ... for a single book). Archives must not contain symlinks, `..` traversal, backslashes, drive letters, or hidden files.

## 2. Folder Layout / 目录结构

```text
books/
  STORY-0001/
    book.json          # Required: metadata, layout, optional readingOrder
    book.pdf           # Required (except in .osr-cues.zip): unencrypted PDF
    narration.mp3      # Optional: MP3 narration track
    page-cues.json     # Optional: verified page-turn timestamps bound by SHA-256
```

The folder name must exactly match `book.json`'s `id`.

## 3. `book.json` Fields / 书目元数据

### Required fields / 必填字段

- `id` *(string)*: Unique book identifier matching `^[A-Z][A-Z0-9]{1,23}-[0-9]{4,}$` (e.g. `STORY-0001`, `PHARB-0001`). Legacy short IDs (`A-01`) remain readable for existing local libraries, but new shared packages should use the standard format.
- `title` *(string)*: Display title (1–160 characters).
- `series` *(string)*: Series or collection name.
- `language` *(string)*: BCP-47 language tag (e.g. `en`, `en-US`).
- `edition` *(string)*: Edition label (e.g. `1`).
- `source` *(string)*: Public provenance note or URL. **Never put local filesystem paths here.**
- `pdf` *(string)*: Must be `"book.pdf"`.
- `layout` *(string)*: Default page layout: `"single"`, `"horizontal"` (left/right spread), or `"vertical"` (top/bottom spread).

### Recommended open-sharing fields / 推荐开源署名字段

- `level` *(string)*: Reading level within the series (e.g. `A`, `Level 1`).
- `license` *(string)*: SPDX license identifier (e.g. `CC-BY-4.0`, `CC0-1.0`, `AGPL-3.0-only`).
- `author`, `illustrator`, `narrator`, `narrationVoice` *(string)*: Creator credits.

### Optional layout & audio fields / 可选排版与音频字段

- `audioSource` *(string)*: Required when `narration.mp3` is present; one of `"original"`, `"video"`, `"synthetic"`.
- `audioDurationSeconds` *(number)*: Duration of `narration.mp3` in seconds.
- `pageLayouts` *(object)*: Per-PDF-page layout overrides, e.g. `{"1": "single", "2": "horizontal"}` (1-based page numbers as strings).
- `readingOrder` *(array of strings)*: Custom reading order listing every reading-page route (`page/<n>`, `page/<n>/0`, `page/<n>/1`) exactly once (useful for print-folded booklets where the back cover shares sheet 1).
- `autoRotate` *(boolean)*: Set `true` for vertical print-folded PDFs where one half-page may be rotated 180° (replaces the legacy `migration` field; both are accepted for backward compatibility).
- `syntheticPages` *(array of ints)*: PDF page numbers narrated with synthetic speech.

### Private fields (never share) / 禁止分享的私有字段

The exporter strips `originalPdf`, `originalAudio`, and `migration` automatically, and `validate --strict` warns if any local filesystem path or private field is present. Never include `reports/` or `learning.sqlite3` / `access.sqlite3` in shared book packs.

## 4. `page-cues.json` Format / 翻页时间表

```json
{
  "pdfSha256": "<64-hex SHA-256 of book.pdf>",
  "audioSha256": "<64-hex SHA-256 of narration.mp3>",
  "cues": {
    "page/1": 0.0,
    "page/2/0": 3.45,
    "page/2/1": 7.12
  }
}
```

- `pdfSha256` and `audioSha256` must match the exact media files.
- Every key in `cues` must be a valid reading-page route for the book.
- Cue timestamps must be finite, non-negative, strictly increasing in `readingOrder`, and strictly less than the audio duration. Pages without narration may be omitted.

## 5. CLI Toolchain / 打包与校验工具

```sh
# Validate a single book folder, a whole library, or a .osr.zip archive
python -m openstoryreader.tools.pack validate path/to/library --strict

# Export a clean shareable full book pack (strips private fields)
python -m openstoryreader.tools.pack export path/to/library --out my-pack.osr.zip --series "Paper Harbour"

# Export a media-free timing recipe pack (book.json + page-cues.json only)
python -m openstoryreader.tools.pack export path/to/library --out my-cues.osr-cues.zip --cues-only

# Import a full pack or apply a cues recipe pack into a target library
python -m openstoryreader.tools.pack import my-pack.osr.zip --root path/to/target-library
```

You can also drag and drop `.osr.zip` or `.osr-cues.zip` directly into **+ Import book** in the web reader, or export any book from **Edit details**.
