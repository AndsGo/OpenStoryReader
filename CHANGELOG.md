# 1.9.18 · 2026-12-30

- **Shelf Navigation Dock & control deduplication**: grouped shelf view tabs, collapsible level chips, and the search/action toolbar inside a unified Warm Paper `#shelfDock` container with right-aligned group reading actions; visually hid the duplicate desktop level dropdown via `.sr-only` (keeping the dropdown fallback on narrow mobile screens and full accessibility), and moved the Organize Books entry exclusively into **⚙ Manage**.
- **Instant `<0.4s` opening feedback & reader loading state**: added immediate `.opening` / `aria-busy` border highlight and corner spinner on clicked book and Continue Reading cards, plus a gentle warm-paper loading state on `#paper` while uncached book pages load.
- **Stable dictation modal layout**: added a responsive minimum placeholder height on `#sceneFrame` and used a dimmed `inert` loading state (`data-loading="true"`) instead of collapsing `#sceneTasks` between questions, eliminating dialog jump/flicker while preventing premature submissions.
- **Cover depth, title sanitization & Warm Paper studio audio bar**: added subtle book-cover drop shadows and padding for print-like depth (tuned for both Light and Warm Night themes), expanded `cleanTitle()` to strip `\ufffd` replacement glyphs and control/zero-width characters across reader/shelf/history views, and replaced the browser-native `<audio controls>` bar in the alignment review dialog with a custom Warm Paper player matching the reader.
- **书架导航坞与控件减法**：将视图标签、可折叠级别胶囊与搜索/连播工具栏收拢为统一的暖纸 `#shelfDock` 分组容器（连续听读/跟读右对齐推开）；桌面端通过 `.sr-only` 视觉隐藏重复的级别下拉框（窄屏手机自动保留下拉框降级并兼顾无障碍），并将「整理绘本」收敛至右上角 **⚙ 管理** 菜单。
- **0ms 点击瞬时反馈与翻页加载态**：点击绘本卡片或「继续听读」瞬间呈现松绿高亮描边与右上角微旋转加载指示，阅读画布 `#paper` 在未命中缓存翻页时呈现柔和暖纸加载过渡，消除弱网等待空白感。
- **听写切题布局稳态**：为 `#sceneFrame` 增加响应式最小高度占位，切题等待原图期间不再折叠 `#sceneTasks`，改为半透明锁定态（`data-loading="true"` + `inert`），彻底消除弹窗上下闪跳。
- **封面质感、书名清洗与复核播放器暖纸化**：为书架封面与续读缩略图增加微内边距与立体书页投影（日/夜双主题适配），扩展 `cleanTitle()` 过滤 `\ufffd` 替换符方框及控制/零宽字符，并将智能对齐复核弹窗内的原生灰底 `<audio controls>` 替换为与阅读页一致的暖纸定制进度条播放器。

# 1.9.17 · 2026-12-29

- **Warm Paper input field styling & embedded password toggle**: unified all text/password/number/search inputs in `app.css` with Warm Paper surface tokens, 10–12px rounded corners, 42–46px touch height, and pine-green focus rings (supporting both Light and Warm Night themes), and embedded the Show/Hide toggle cleanly inside the login password input.
- **全站暖纸风格输入框与密码显隐内嵌设计**：在 `app.css` 中统一重设计全站文本、密码、数字与搜索输入框（日/夜双主题暖纸底色、圆角边框、42–46px 舒适高度与松绿聚焦光环），并将登录页的「显示 / 隐藏」按钮内嵌至密码框右侧。

# 1.9.16 · 2026-12-29

- **Warm Paper web login page replacing native browser Basic Auth popup**: added `login.html` / `login.js` matching the Warm Paper Light/Night theme and `POST /login` in `http.py` (issuing the `HttpOnly; SameSite=Lax` `osr_family` session cookie). Shared/LAN/Docker browser access now presents a styled bilingual sign-in card with inline error feedback and password visibility toggle instead of the browser's native Basic Auth prompt, while preserving `Authorization: Basic` compatibility for API clients and `/pair/<token>` QR pairing.
- **暖纸风格网页登录页替代原生浏览器密码弹窗**：新增符合 Warm Paper 日/夜双主题设计语言的登录页（`login.html` / `login.js`）与 `POST /login` 会话接口（签发与扫码配对一致的 `HttpOnly; SameSite=Lax` Cookie）。局域网共享与 Docker 模式不再弹出浏览器原生 Basic Auth 弹窗，改为中英双语暖纸登录卡片（支持密码显隐切换与行内错误提示），同时保留 API `Authorization: Basic` 与 `/pair/<token>` 扫码免密兼容。

# 1.9.15 · 2026-12-29

- **Out-of-the-box Linux/macOS Whisper transcription (`pywhispercpp`)**: added `_transcribe_pywhispercpp` with cached model loading and zero-subprocess 16 kHz WAV reading in `narration.py`, auto-installation of `pywhispercpp` when downloading Whisper GGML models on systems without `whisper-cli` or FFmpeg's `whisper` filter (`model_download.py`), and Whisper engine detection in `environment.py`. Fresh Ubuntu/Linux deployments now run full 4-stage anchored alignment, per-page listening verification, and environment benchmarks out of the box.
- **Linux/macOS 开箱即用 Whisper 引擎支持（`pywhispercpp`）**：在 `narration.py` 新增基于 `pywhispercpp` 的本地转写后端（支持模型实例常驻缓存与 WAV 零进程直读），在 `model_download.py` 下载 GGML 模型时对缺少 `whisper-cli` 或 FFmpeg `whisper` 滤镜的系统自动安装 `pywhispercpp`，并在 `environment.py` 同步识别就绪状态。全新 Ubuntu/Linux 环境无需手动编译 FFmpeg 8 或 `whisper.cpp` 即可直接跑通四阶段锚点对齐、逐页回听校验与环境自检基准测试。

# 1.9.14 · 2026-12-29

- **Sample-exact Web Audio WAV slicing for VBR MP3 dictation**: added `audioClips.slice()` (`OfflineAudioContext` 44.1 kHz linear decode + LRU buffer cache + in-memory 16-bit WAV `Blob` slicing) in dictation playback, eliminating coarse 100-bucket Xing VBR seek drift (`±0.6s`) that could truncate words when paired with tight `ends` timestamps while preserving pitch-stretched slow playback (`0.72x`).
- **Adaptive PCM envelope boundary relaxation (`relax_span`) & exact WAV verification**: fixed `speech_ends` snapping in `anchor_align.py`, bridged final stop-consonant closures (`/g/`, `/k/`, `/t/`) so word endings are never shaved off, blocked trailing `"Connections"` outro headers in `says_page`, and switched per-page clip verification to direct PCM WAV slices matching saved `[start, end]` boundaries 1:1.
- **听写原音采样级零误差切片播放（彻底消除 VBR MP3 跳转偏移）**：前端新增 `audioClips.slice()`（`44.1 kHz` 全流线性解码 + 按书 LRU 缓存 + 内存 WAV 切片播放），彻底根除浏览器 `<audio>` 对动态码率 VBR MP3 执行 `currentTime` 跳转时的 Xing 索引表字节偏移（曾导致后半句被提前掐断），同时完整保留 `0.72x` 慢速重听保调效果。
- **自适应声波包络收音松弛（`relax_span`）与校验区间 1:1 统一**：修复 `anchor_align.py` 语音段尾点吸附并自动跨越尾塞音（如 `hug` 的 `/g/`）闭塞静音期以保留饱满收音，拦截末页 `"Connections"` 片尾过渡词，并将回听校验改为内存直切 WAV，确保校验区间与最终落盘 `[start, end]` 采样级完全一致。

# 1.9.13 · 2026-12-29

- **4-stage anchored audio-to-page alignment & dual-Whisper clip verification**: added pause-segmented ASR transcription (`segment_align.py`), Smith-Waterman local word-sequence anchoring, `<star>` wildcard CTC forced alignment (`anchor_align.py`) to absorb unprinted intros, sound effects, and outros without shifting subsequent pages, and dual-Whisper per-page clip listening verification with phonetic homophone normalization.
- **Per-page `ends` & verified-only original audio in dictation**: `page-cues.json` now supports optional `ends` and `verified` fields (100% backward-compatible with existing books and `.osr.zip` packs); dictation, single-page loop, and shadowing trim playback cleanly at `ends`, while unverified pages automatically fall back to synthetic speech so mismatched clips never play during shelf/level continuous dictation.
- **四阶段锚点对齐与双模型回听复验引擎**：新增停顿切分转写（`segment_align.py`）、Smith-Waterman 局部词序列锚定、带 `<star>` 旁白吸收状态的 CTC 强制对齐（`anchor_align.py`，自动跳过未印刷片头导读、音效与片尾互动提问而不挤压后续页），以及双 Whisper 模型逐页切片回听校验与英语音素骨架同音词识别。
- **单页结束点 `ends` 截断与听写「宁缺毋错」原音保障**：`page-cues.json` 新增可选 `ends` 与 `verified` 字段（100% 兼容既有书库与 `.osr.zip` 合集包）；听写练习、单页循环与逐页跟读严格按 `ends` 截断片尾旁白，未通过回听校验的页面在连续听写中自动回退自然合成语音，彻底消除语音与页面文字错乱。

# 1.9.4 · 2026-12-23

- **Natural Voice TTS (Kokoro-82M ONNX)**: added optional `kokoro-onnx` synthesis with persistent disk WAV caching (`~/.openstoryreader/tts-cache/`) for dictionary lookups, isolated word pronunciation, and uncued sentence fallbacks (automatically falling back to eSpeak NG when uninstalled). Added one-click verified model download (`~115 MiB` INT8 + 54-voice pack), 8 localized US/UK voice options, and live voice preview in **⚙ Manage → Processing environment**.
- **自然人声朗读升级（Kokoro-82M）**：接入基于 `kokoro-onnx` 的本地自然人声引擎与持久化音频缓存，大幅提升点读查词与听写兜底音质（未安装时无缝回退 eSpeak）；在 **⚙ 管理 → 处理环境** 中支持一键 SHA-256 校验下载模型（约 115 MiB）、中/英双语 8 款美/英男女音色切换与即时试听。

# 1.9.3 · 2026-12-23

- **Warm Paper UI & unified linear icon system**: switched the top header to Warm Paper light surface so the new headphone-book icon stands out cleanly, stylized all `<select>` dropdown popups with `appearance: base-select` Warm Paper cards, fixed mobile reader button wrapping and night-mode toggle visibility, softened night-mode illustration glare, and replaced remaining emojis with a centralized 24×24 linear SVG icon registry (`ICONS` in `language.js`).
- **Dictation P0 + P1 overhaul**: fixed audio metadata race before seeking to `clip.from`, prioritized original book narration (`clip !== null`) over synthetic speech when matching saved/review words, added setup audio-source badges and mode hints, live playing indicator, `R`/Space replay shortcut, and completion score badges.
- **暖纸轻顶栏与全站统一线性图标体系**：顶栏升级为暖纸浅底以突出全新「戴耳机的绘本」品牌图标；全站 `<select>` 弹出列表重设计为日/夜双主题圆角浮层卡片；修复手机端阅读按钮竖排挤压与夜间太阳图标显示，柔化夜间书页眩光，并以集中式 24×24 线性 SVG 图标库彻底清零界面中的彩色系统 Emoji。
- **听写模块 P0 + P1 全面升级**：修复首次切歌未等元数据就绪导致从头播放的 Bug，生词本/错题复习优先匹配带原音时间点的绘本页，并在准备页展示音源状态徽章与模式说明，答题页增加播放态高亮、`R`/空格快捷重听及结算成绩徽章。

# 1.9.2 · 2026-12-19

- **Snappier audio-to-page auto-turn**: switched active playback sync from ~250ms `timeupdate` to a 60Hz `requestAnimationFrame` loop (stopped on pause/exit), added background prefetching for the next 1–2 pages plus the next timed page (handling spread books), and added a subtle 0.15s visual lead-in during playback so pages flip right as narration begins.
- **更精准跟手的听读自动翻页**：音频播放期间改用 60Hz `requestAnimationFrame` 高频驱动翻页与进度条（暂停即停），新增下 1~2 页及下一个有时间点页面的后台静默预加载（兼容对开拆分绘本，到点 0ms 瞬切），并加入 0.15 秒自然视觉提前量，消除约 0.5 秒的翻页滞后感。

# 1.9.1 · 2026-12-19

- Dynamically inject the package version into the web footer from `current_version()` instead of a hardcoded string, fixing automated updater probe verification.
- 修复页脚版本号硬编码导致的在线升级探活校验失败，改为由服务端动态注入当前包版本号。

# 1.9.0 · 2026-12-19

- **Zero-friction family UX**: added password-free QR pairing links (`/pair/<token>` sets an `HttpOnly; SameSite=Lax` cookie so phones/tablets open directly on scan), a shelf **Continue Reading** hero card with one-tap resume, web **Delete book** from the book menu and editor, and a collapsible auto-wrapping level grid (no horizontal scrolling for 30+ level libraries).
- **Reader & studio polish**: replaced the native `<audio>` strip with a unified Warm Paper custom scrubber (play/pause, seekable track, time display), added inline SVG icons to shelf view & practice buttons, and added a **Batch auto-align** queue (`⚙ Manage → Batch auto-align`) with live progress and cancel support.
- **更「傻瓜化」的家庭日常体验**：新增**扫码免密配对**（`/pair/<token>` 自动写入 `HttpOnly; SameSite=Lax` Cookie，手机/平板扫码即开）、书架顶部**「接着上次读」**一键续读卡片、网页端**删除绘本**（书卡菜单与编辑页均支持二次确认删除），以及**可折叠自适应换行级别网格**（30+ 级别也能一键展开扫视、点选后自动收起，告别横向滚动条）。
- **阅读器与批量工具升级**：将原生浏览器音频条替换为统一的暖纸风格自定义进度条；为书架视图与练习按钮配上精致线性 SVG 图标；新增**批量自动对齐队列**（`⚙ 管理 → 批量自动对齐`），支持按级别或全库一键自动排期并实时显示进度与取消。

# 1.8.0 · 2026-12-19

- **Shareable book package spec & toolchain**: added `docs/book-format.md` and `python -m openstoryreader.tools.pack` (`validate`, `export`, `import`) supporting full open-licensed `.osr.zip` packs and media-free `.osr-cues.zip` timing recipes (matched by PDF/MP3 SHA-256), plus `autoRotate` support and web one-click shelf/book export & drag-and-drop pack import.
- **Refactored Warm Paper Library UI & `DESIGN.md`**: extracted semantic CSS custom properties into `static/app.css`, added Warm Night Mode (`🌙/☀`), unified parent/library administration into the header `⚙ Manage` menu, hid the top header during reading for a ~31% taller desktop illustration canvas with floating side arrows, added 60-card progressive shelf loading for 2,000+ book libraries, "Unread only" filter, level progress indicator, redesigned pine-green checkboxes, toast notifications, and defaulted auto page-turn ON for timed pages.
- **绘本包开放规范与工具链**：新增 [docs/book-format.md](docs/book-format.md) 与 `python -m openstoryreader.tools.pack`（校验/导出/导入），支持完整开源绘本包（`.osr.zip`）与无版权媒体的纯翻页时间配方包（`.osr-cues.zip`，按 SHA-256 自动匹配）；支持 `autoRotate` 字段，并在书架与编辑页提供一键导出及拖入导入。
- **暖纸绘本馆界面重构与 `DESIGN.md`**：样式抽离为独立 `static/app.css` 并全面使用 `:root` 语义变量，新增**夜间暖暗模式**（`🌙/☀`）；家长与书库操作统一收进顶栏 `⚙ 管理`；阅读页隐藏顶栏实现真·沉浸大画幅与两侧悬浮翻页；新增大书库 60 本渐进加载、「仅看未读」、本级进度、松绿圆角自定义复选框、Toast 轻提示，并将有时间点页面的「自动翻页」设为默认开启。

# 1.7.1 · 2026-12-19

- Removed the parent PIN lock system for a cleaner family-first UI while preserving read-only LAN sharing, per-device reader approval and recording permissions in `access.sqlite3`.
- Added continuous group listening & read-aloud handoff: launch **Play group** or **Practice group** directly from any level, favorites or search result; switch **Prev book / Next book** inside the reader; optional auto-play next book with a 5/10/unlimited cap; and one-tap **Finish & practice next book** on the last page of read-aloud practice.
- 移除家长 PIN 锁体系，大幅精简顶栏和日常操作；保留手机/平板只读共享、设备审批分配读者及录音权限开关（数据库结构兼容，无需迁移）。
- 新增按级别/收藏/搜索结果的**连续听读**与**连续跟读衔接**：书架一键开跑自动定位下一本未读完绘本，阅读页内支持「上一本 / 下一本」、读完过场提示、可选「自动连播下一本」（可设 5/10 本上限），以及逐页跟读末页一键衔接下一本第 1 页继续跟读。

# 1.7.0 · 2026-12-19

- Effortless local onboarding: auto-detect browser language, auto-create a writable default library seeded with the three sample books, and make the parent PIN optional on local loopback (while keeping Docker parent portals and LAN sharing strictly locked).
- Zero-config importing & alignment: built-in pure-Python MP3 duration probing with LAME delay/padding trimming (no FFmpeg/ffprobe needed to import MP3s), batch drag-and-drop for multiple files or whole folders with auto-pairing, one-click verified downloads for English Tesseract OCR data (`eng.traineddata`) and standalone `whisper-cli` on Windows x64, and persistent SQLite book hash caching for fast restarts.
- Easier family sharing & Windows distribution: one-click in-app LAN sharing with built-in SVG QR code, manual footer update check, Windows system tray icon, selective static/page `Cache-Control`, and automated Windows portable ZIP builds in GitHub Releases. Database schemas remain compatible with 1.6.x.
- 简化本机首次上手：自动匹配浏览器中英文、自动创建含 3 本样书的默认可写书库、本机家长 PIN 改为可选（Docker 管理端与局域网共享仍严格锁定）。
- 零配置导入与对齐：内置纯 Python MP3 探测（支持 LAME 裁剪校准，导入 MP3 无需 FFmpeg/ffprobe）、支持多文件或整个文件夹批量拖入并自动配对同名 PDF/MP3、网页内一键校验下载英文 OCR 数据与 Windows x64 独立 `whisper-cli` 引擎、新增 SQLite 持久化书库哈希缓存加速二次启动。
- 更顺手的家庭共享与分发：网页内一键开启手机/平板局域网共享并生成二维码、页脚手动检查更新、Windows 系统托盘图标、静态资源与书页图片分级缓存，以及 GitHub Releases 自动构建 Windows 免安装压缩包。学习与权限数据库结构兼容 1.6.x。

# 1.6.3 · 2026-12-18

- Windows managed installation adds Install.cmd, Reader.cmd and Update.cmd with release checks, backups and rollback.
- Windows 新增独立安装、启动和升级入口，支持正式版校验、自动备份和失败回退。书库和学习数据库格式不变。

# 1.6.2 · 2026-12-18

- Word questions now play the full timed page, including slow replay and review. A pause in the narration can no longer cut the target word out of the passage. Full sentence mode keeps pause detection.
- 三种单词题、慢速重播和错词复习都使用完整的本页音轨，避免按停顿切分时漏掉目标词。整句听写仍可分句。沿用 1.6.1 书库与家庭数据格式。

# 1.6.1 · 2026-12-18

One Dictation entry for four illustrated modes. The reader prefers the book recording and uses page audio when pauses are ambiguous. Saved words and older mistakes can use matching pages from reading history. The 1.6.0 database schema is unchanged.

统一听写入口，四种模式都在原图上遮词或遮句。优先播放书中录音，分句不确定时播放整页。生词与旧错词可以从阅读记录匹配原图。沿用 1.6.0 数据库结构。

# 1.6.0 · 2026-12-17

Practice directly on the illustrated page with word choices, letter tiles, typed gaps or full sentences. Replay the book audio on timed single-sentence pages or use labeled local speech. Review missed items in context. Back up both databases before upgrading.

新增绘本情景听写和进阶整句听写，在原页遮词、播放单句页音轨或本地合成朗读，支持回到原图复习。升级前请备份学习和权限数据库。

# 1.5.0 · 2026-12-17

Practice words from a page, an entire book, saved vocabulary or past mistakes. Choose, assemble or type what you hear. Local speech and in-browser grading keep typed answers private. The first sync adds a per-reader dictation table. Back up before upgrading.

新增单词听写，支持听音选词、字母拼词和键盘听写。可从当前页、整本绘本、生词本或错词中练习。使用本地合成发音和浏览器判分。升级前请备份，首次同步会自动添加听写记录表。

# 1.4.1 · 2026-12-17

The reader and live demo open in English by default. Choose Simplified Chinese on the shelf or during setup. The browser remembers your choice. On narrow screens playback controls appear above the page.

阅读器和在线试读默认显示英文，可在书架或首次设置时切换简体中文。浏览器记住选择，窄屏阅读时播放控件移到书页上方。无需转换绘本或迁移学习记录。

# 1.4.0 · 2026-12-17

Add local page questions, evidence prompts, partner discussion, sentence building and oral English starters. Answers are temporary. No media conversion, account, AI provider or database migration is required.

新增「故事互动」，支持逐页提问、阅读理解、找依据、同伴讨论及英语表达练习。回答不上传、不保存。无需重新入库或迁移数据库。

# 1.3.1 · 2026-12-17

Enable HTTPS on the authenticated family reader with Python or a Compose overlay. Generate a private LAN certificate locally, verify mobile trust and review device access before recording. Existing books and databases require no migration.

家庭阅读端支持 HTTPS。增加本地证书工具、Docker 配置和移动设备信任指南。保留儿童录音默认关闭、临时回放与按读者记次。仅切换访问协议时无需迁移书库和数据库。

# 1.3.0 · 2026-12-17

Practice a page aloud, compare its narration with one temporary local take and log completed attempts. Parent opt-in and browser permission are required for recording. Existing libraries and older learning backups remain readable.

新增逐页跟读、临时录音回放、原音对比和按读者统计。录音默认关闭，录音内容不上传、不备份。旧书库无需迁移，升级前请备份学习数据库。

# 1.2.0 · 2026-12-16

Tap English words for offline pronunciation and Chinese glosses. Save per-reader cards, review with hidden meanings and sync mastery through the family database. Existing media and timing files stay unchanged.

点读英文单词、查看中文释义，按读者收藏并复习。支持扫描页按需识别。升级前请备份学习数据库，重新安装依赖或重建 Docker 镜像。

# 1.1.0 · 2026-12-16

Create a narrated book directly from import. Check local tools, optionally install a verified English Whisper model and listen through pending pages before publishing.

导入 PDF 和 MP3 后直接进入制作流程。自动检查处理环境，可选安装英文模型，支持连续试听、定位待确认页和发布前时间检查。原有书库及时间表格式不变。

# 1.0.2 · 2026-12-16

[Live demo / 在线体验](https://andsgo.github.io/OpenStoryReader/) · Read all 11 pages of three original stories with synchronized English narration. No account, installation or saved progress. Local examples remain unchanged.

电脑、手机和平板打开链接即可阅读。点击播放后跟随合成朗读翻页，支持手动翻页、语速调节和单页循环。在线版为《夜班火车》补读结尾，为 Lantern Steps 补读四页。

# 1.0.1 · 2026-12-16

Start with all books, search across levels and play directly on laptop screens. Fixed a shelf error during first PIN setup. See the [Python and Docker guide](README.md).

首次打开显示全部绘本，支持跨级搜索。修正首次 PIN 设置的书架报错和笔记本首屏播放布局。[安装与部署](README.zh-CN.md)。

# 1.0.0 · 2026-12-15

Replaced legacy samples with reproducible Paper Harbour demos. Isolated Windows runtime collection and added Docker package inventories.

First local release for public distribution. Preserves the 0.9 library, learning and device schemas. Adds a reviewed media inventory, bundled project source, privacy notice, restricted browser content policy, quieter HTTP logging, dependency constraints, packaging checks and Docker health reporting.

See docs/acceptance.md for prior milestones and test evidence.
