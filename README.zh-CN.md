<p align="center"><img src="docs/media/logo.png" width="104" alt="OpenStoryReader"></p>
<h1 align="center">OpenStoryReader</h1>
<p align="center"><strong>让 PDF 绘本跟着 MP3 朗读自动翻页 —— 免费开源、本地优先、零云端的家庭有声绘本馆。</strong></p>
<p align="center">
  <a href="https://andsgo.github.io/OpenStoryReader/"><strong>▶ 在线试读体验（无需安装）</strong></a> ·
  <a href="https://www.bilibili.com/video/BV1gZUkz5EVX/"><strong>📺 哔哩哔哩完整演示</strong></a> ·
  <a href="https://github.com/AndsGo/OpenStoryReader/releases/latest"><strong>⬇ 下载 Windows 免安装版</strong></a>
</p>
<p align="center">
  <a href="README.md">English</a> ·
  <a href="docs/guide.zh-CN.md">使用指南</a> ·
  <a href="docs/book-format.md">绘本包规范</a> ·
  <a href="CHANGELOG.md">v1.9.4 发布说明</a> ·
  <a href="ROADMAP.md">路线图</a>
</p>

<p align="center">
  <a href="https://github.com/AndsGo/OpenStoryReader/releases/latest"><img src="https://img.shields.io/github/v/release/AndsGo/OpenStoryReader" alt="Release"></a>
  <a href="https://github.com/AndsGo/OpenStoryReader/actions/workflows/test.yml"><img src="https://img.shields.io/github/actions/workflow/status/AndsGo/OpenStoryReader/test.yml?branch=main&label=tests" alt="Reader tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-AGPL--3.0--only-green" alt="AGPL-3.0"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/Python-3.11%2B-blue" alt="Python 3.11+"></a>
  <a href="compose.yaml"><img src="https://img.shields.io/badge/Docker-Compose-2496ED" alt="Docker Compose"></a>
  <img src="https://img.shields.io/badge/local--first-24624c" alt="Local-first">
</p>

## 90 秒全景演示（含绘本原声）

https://github.com/user-attachments/assets/5bff7a3a-9b63-4ddb-a4ce-fe0c591cfab0

> 基于 **v1.9.2** 真实界面录制（A 级分级书库示例）：2,000+ 书库可折叠级别筛选、60Hz 自动翻页实播原声、点读查词加生词本、逐页跟读、故事互动拼句、原图遮词听写、护眼夜间模式与手机扫码免密共享。也可前往 [哔哩哔哩观看（中文）](https://www.bilibili.com/video/BV1gZUkz5EVX/) 或 [YouTube 观看（English）](https://youtu.be/nXIB7cK2xCY)。

---

## 核心亮点

| 维度 | 体验与能力 |
|---|---|
| **零摩擦听读** | 拖入 PDF + MP3（或整个文件夹 / `.osr.zip` 绘本包）自动同名配对，**导入与播放无需 FFmpeg**。60Hz 高频自动翻页 + 下一页预加载，支持调速、单页循环、连续听读与连续跟读。 |
| **听说读写离线闭环** | **点读查词**（离线英汉词典 + 生词本复习）、**逐页跟读**（听原音 + 可选本机临时录音对比）、**故事互动**（图文问答 + 词块造句）、**听写练习**（原图遮词 + 语境选词/拼词/整句听写）。 |
| **专为大书库设计** | 可折叠自适应换行级别网格、跨级秒搜、顶部**「接着上次读」**一键续读、「仅看未读」、60 本渐进加载、SQLite 哈希缓存加速二次启动，以及睡前护眼**夜间暖暗模式**（`🌙/☀`）。 |
| **本地优先，家庭安心** | 绘本、进度与多孩子独立档案全部保存在家里设备——零云端账号、零上传、无广告。同一 Wi-Fi 下点击**手机/平板阅读**生成二维码，**扫码免密直接打开**。 |

---

## 30 秒极速上手

### 方式 1：Windows 免安装版（最推荐，无需装 Python）

1. 前往 [Releases](https://github.com/AndsGo/OpenStoryReader/releases/latest) 下载 `OpenStoryReader-*-win-x64.zip`（建议核对 `SHA256SUMS`），完整解压到任意目录。
2. 双击 **`StartReader.cmd`**（或 `OpenStoryReader.exe`），浏览器自动打开 `http://127.0.0.1:8766/`，首次运行会自动创建可写默认书库并内置 3 本样书。
   - *SmartScreen 提示*：开源版未购买商业代码签名，若 Windows 提示“未识别的应用”，点 **更多信息 → 仍要运行**。
   - *托盘与更新*：启动后自动驻留系统托盘（右键可打开或退出），页脚支持手动点击 **检查更新**。
3. 点右上角 **`⚙ 管理 → ＋ 导入绘本`**，拖入单本 PDF/MP3、整个文件夹或 `.osr.zip` / `.osr-cues.zip` 绘本包即可上架。
4. 手机或 iPad 听读：点顶部 **`手机/平板阅读 → 开启局域网共享`**，同一 Wi-Fi 下扫码免密直达，学习进度实时同步。

### 方式 2：Windows 一键升级版（源码托管）

1. 安装 Python 3.12 或 3.13（勾选加入 PATH），将官方 [source.zip](https://github.com/AndsGo/OpenStoryReader/releases/latest/download/source.zip) 解压到可信短路径。
2. 双击 **`Install.cmd`** 安装一次，之后双击 **`Reader.cmd`** 打开 `http://127.0.0.1:8770/` 并选择书库。
3. 每次发布新版本后，双击 **`Update.cmd`** 自动校验 `SHA256SUMS`、备份程序与家庭数据库、安装并自动探活验收，失败自动回退。

<details>
<summary><strong>方式 3：源码运行（Windows / macOS / Linux）或 Docker 家庭部署</strong></summary>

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

若只想试读内置的 3 本样书（不建可写书库），在启动命令末尾加 `--root src/openstoryreader/examples`。

**Docker 家庭只读部署**：先在电脑制作好书库，再按[家庭部署指南](docs/guide.zh-CN.md#docker-compose-只读书库与学习数据卷)挂载到 Docker（阅读端 `8767`，家长管理端 `8768`）。

| 能力 | 本地版 / Windows 免安装版 | Docker 家庭版 |
|---|---|---|
| 阅读、60Hz 自动翻页、手机/平板访问 | 一键开启局域网扫码免密共享 | 默认仅本机 |
| 进度同步、多儿童档案、阅读统计 | 支持 | 支持 |
| 导入 PDF/MP3、`.osr.zip` 与编辑时间点 | 支持 | 书库只读 |
| Whisper 自动对齐与批量队列 | 网页一键下载引擎/模型 | 容器外处理 |

</details>

---

## 界面实景（v1.9.2）

| 分级书架与连续听读（A 级书库示例） | 沉浸式阅读与 60Hz 自动翻页 |
| --- | --- |
| ![v1.9.2 A 级分级书架，含可折叠级别网格、连续听读与夜间模式](docs/media/shelf.png) | ![v1.9.2 沉浸式阅读页，含悬浮翻页、暖纸自定义音频进度条与自动翻页](docs/media/reading.png) |
| 支持可折叠级别网格、「接着上次读」一键续读、按级别/收藏连续听读与连续跟读，以及夜间暖暗模式（`🌙/☀`）。 | 隐藏顶栏的大画幅沉浸阅读、两侧悬浮翻页、60Hz 高频自动翻页与下一页预加载、暖纸自定义进度条、单页循环与调速。 |

### AI 智能对齐与逐页时间点复核

在 **`⚙ 管理 → 处理环境`** 中可下载本机英文 Whisper 模型（如 `Base.en`），Windows x64 下支持一键下载独立 `whisper-cli` 引擎与英文 OCR 数据（也兼容含 Whisper 滤镜的 FFmpeg）。支持 **`⚙ 管理 → 批量自动对齐`** 按级别排队处理，也可在复核界面以 `±0.1s` 精细微调：

![A-02 My Dog 的智能对齐与时间点复核界面](docs/media/review.png)

---

## 互动学习与标准绘本包

- **点读查词与生词本**：点选书中任意英文词即可查看离线 [ECDICT](NOTICE.md#offline-english-dictionary--离线英汉词典) 中文释义与美式发音，一键加入 **生词本** 分轮复习。
- **逐页跟读与手机 HTTPS 录音**：听原音后跟读并计入 **阅读统计**。可选本机临时录音对比（最长 2 分钟、不上传、切页即清），手机/平板录音见[家庭 HTTPS 录音指南](docs/guide.zh-CN.md#家庭-https-录音)。
- **故事互动**：围绕当页画面开展理解问答、开放讨论与词块拼句，全离线、不录音、不上传答案（[使用说明](docs/guide.zh-CN.md#故事互动)）。
- **原图遮词听写**：直接在绘本原图上遮盖目标词，支持**听音选词、字母拼词、键盘听写、进阶整句听写**，自动沉淀错题复习队列。
- **标准 `.osr.zip` / `.osr-cues.zip` 绘本包**：通过 `⚙ 管理 → 导出绘本包` 或 `python -m openstoryreader.tools.pack` 一键打包整套绘本，或导出不含版权媒体的纯时间配方包（按 SHA-256 自动匹配），详见[绘本包规范](docs/book-format.md)。

---

## 参与项目与开源合规

- **界面语言**：自动跟随浏览器语言（简体中文 / English），也可在顶栏随时切换。
- **文档导航**：[使用指南](docs/guide.zh-CN.md) · [绘本包规范](docs/book-format.md) · [更新日志](CHANGELOG.md) · [路线图](ROADMAP.md) · [验收记录](docs/acceptance.md)
- **社区与隐私**：[贡献指南](CONTRIBUTING.md) · [行为准则](CODE_OF_CONDUCT.md) · [隐私说明](PRIVACY.md) · [安全反馈](SECURITY.md)

项目代码采用 [AGPL-3.0-only](LICENSE)。再分发前请查看[样书权属](docs/rights.md)及[第三方声明](NOTICE.md)，仅导入有权使用的绘本和音频。
