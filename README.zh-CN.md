<p align="center"><img src="docs/media/logo.png" width="104" alt="OpenStoryReader"></p>
<h1 align="center">OpenStoryReader</h1>
<p align="center">让 PDF 绘本跟着 MP3 朗读自动翻页。</p>
<p align="center"><strong><a href="https://andsgo.github.io/OpenStoryReader/">▶ 在线体验三本有声绘本 · 无需安装或注册</a></strong></p>
<p align="center"><a href="README.md">English</a> · <a href="docs/guide.zh-CN.md">使用指南</a> · <a href="docs/book-format.md">绘本包规范</a> · <a href="CHANGELOG.md">v1.9.2 发布说明</a> · <a href="ROADMAP.md">路线图</a></p>

[![Release](https://img.shields.io/github/v/release/AndsGo/OpenStoryReader)](https://github.com/AndsGo/OpenStoryReader/releases/latest)
[![Reader tests](https://github.com/AndsGo/OpenStoryReader/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/AndsGo/OpenStoryReader/actions/workflows/test.yml)
[![AGPL](https://img.shields.io/badge/license-AGPL--3.0--only-green)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-blue)](pyproject.toml)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED)](compose.yaml)
![Local-first](https://img.shields.io/badge/local--first-24624c)

导入绘本和朗读，手动标记每页的开口，或用本机 Whisper 生成候选时间。复核发布后，孩子可以在电脑、手机或平板上一页一页跟着听。书库和阅读记录保存在家里，无需云端账号。

**界面语言** 本地版和[在线试读](https://andsgo.github.io/OpenStoryReader/)会优先按浏览器语言自动选择中文或英文，也可在顶部下拉菜单手动切换（当前浏览器会为该地址记住选择）。首次打开本机版会自动创建默认可写书库并放入 3 本样书，无需设置账号或 PIN。

在线试读含 11 页英文合成朗读，支持自动翻页、调速和单页循环，不保存进度。下方动图演示基本听读流程，书架与阅读页截图来自 **v1.9.2** 本地版（加载 A 级分级书库示例）。

![从 A 级书架打开 A-02 My Dog，跟随音频自动翻页演示](docs/media/demo.gif)

*动图来自 v1.9.2 本地版真实界面（A 级书库示例，已压缩等待时间，不含声音）：从 A 级书架打开 `A-02 · My Dog` 并跟随音频逐页自动翻页。*

## 快速开始：Windows 免安装版（最简单）

1. 前往 [Releases](https://github.com/AndsGo/OpenStoryReader/releases/latest) 下载 `OpenStoryReader-*-win-x64.zip`（建议核对同页 `SHA256SUMS`），完整解压到任意目录。
2. 双击 **StartReader.cmd**（或 `OpenStoryReader.exe`），浏览器会自动打开 `http://127.0.0.1:8766/`。
   - 若 Windows Defender SmartScreen 提示“未识别的应用”（开源版未购买商业代码签名），点击 **更多信息 → 仍要运行**。
   - 若提示缺少 `vcruntime140.dll`，按窗口链接安装微软官方 x64 VC++ 运行库即可。
3. 直接阅读自带的 3 本样书，或点击 **＋ 导入绘本**，拖入单本 PDF/MP3 或**整个文件夹**（自动按同名配对 PDF 与 MP3，**无需安装 Python 或 FFmpeg 即可导入播放**）。
4. 想用手机或 iPad 听读？点顶部 **手机/平板阅读 → 开启局域网共享**，同一 Wi-Fi 下**扫码免密直接打开**，进度实时同步。页脚提供 **检查更新**（仅点击时联网查询）；Windows 免安装版启动后会自动驻留系统托盘（右键可打开或退出）。

## Windows 一键升级（源码托管版）

1. 安装 Python 3.12 或 3.13 并将 python 加入 PATH。将官方 [source.zip](https://github.com/AndsGo/OpenStoryReader/releases/latest/download/source.zip) 解压到可信的短路径，保留此目录作为启动入口。
2. 联网双击 **Install.cmd** 安装一次，之后双击 **Reader.cmd** 打开 http://127.0.0.1:8770/ 并选择书库。可为脚本创建桌面快捷方式。
3. 等学习记录同步、入库和对齐完成后，双击 **Update.cmd**。工具会查询 GitHub 并自动安装更新的正式版，已是最新版时保持运行。

程序位于 `%LOCALAPPDATA%\OpenStoryReader`。升级前核对 GitHub 附件摘要及 SHA256SUMS，准备好依赖后暂停阅读器，将程序和家庭数据分别压缩到 backups。新版使用数据库副本验收，安装或验收失败时恢复原程序。意外中断后请先再次运行 **Update.cmd**。备份含家庭隐私，请妥善保管。外部绘本需另行备份。

原源码安装和 Docker 仍独立运行。要沿用原有本机档案，请先关闭两边的阅读器并备份两边的数据，在首次启动前将旧版学习库和权限库一起复制到空的 family 目录，选择同一书库路径。不要覆盖已有档案。Docker 用户继续保留原卷并重建镜像。

## 先听一本样书

下载 [source.zip](https://github.com/AndsGo/OpenStoryReader/releases/latest/download/source.zip) 并解压，在含 pyproject.toml 的目录打开终端。需要 Python 3.11 或更高版本。三本样书试读无需安装 FFmpeg、OCR 或模型。暂不提供预构建 Docker 镜像（Windows 免安装包可直接从 Releases 下载）。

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

打开[本地阅读器](http://127.0.0.1:8766)，选择 **全部绘本 → The Night Train → 开始听读**。看看画面是否从红色火车切换到绿灯。朗读结束后点击「下一页」查看结尾。在任意级别搜索 Night，清空搜索即可回到所选级别。按 Ctrl+C 停止服务。

## 选择运行方式

| 能力 | Python 本地版 | Docker 家庭版 |
|---|---|---|
| 阅读、自动翻页、手机和平板访问 | 局域网需开启共享 | 默认仅本机 |
| 进度同步、儿童档案、家长管理 | 支持 | 支持 |
| PDF 和 MP3 导入、时间点编辑 | 本机管理页 | 书库只读 |
| OCR、Whisper 对齐 | 需另配工具 | 容器不含处理工具 |

**制作绘本**　去掉启动命令末尾的 `--root src/openstoryreader/examples` 再运行，首次会自动创建默认书库。导入 MP3 已内置时长解析，无需安装 FFmpeg 即可上架听读；仅在使用 **Whisper 自动对齐** 时需要支持 Whisper 滤镜的 FFmpeg 与本地模型。扫描页可在「处理环境」中一键下载英文 OCR 数据（Windows 托管版/免安装版已内置 Windows OCR）。

**家庭阅读**　先在电脑制作，再按[家庭部署指南](docs/guide.zh-CN.md#docker-compose-只读书库与学习数据卷)把书库挂载到 Docker。阅读端默认 8767，管理端默认 8768。

## 孩子如何阅读

| 分级书架与连续听读（A 级书库示例） | 沉浸式阅读与自动翻页 |
| --- | --- |
| ![v1.9.2 A 级分级书架，含可折叠级别网格、连续听读与夜间模式](docs/media/shelf.png) | ![v1.9.2 沉浸式阅读页，含悬浮翻页、暖纸自定义音频进度条与自动翻页](docs/media/reading.png) |
| 支持可折叠级别网格、「接着上次读」一键续读、按级别/收藏连续听读与连续跟读，以及夜间暖暗模式（`🌙/☀`）。 | 隐藏顶栏的大画幅沉浸阅读、两侧悬浮翻页、60Hz 高频自动翻页与下一页预加载、暖纸自定义进度条、单页循环与调速。 |

### 听写练习

在安装版中打开 **The Night Train → 听写练习 → 当前书页 → 开始听写**。每道题都显示绘本原图。**听音选词、字母拼词、键盘听写** 会遮住当前页识别出的所有同名目标词。**进阶 · 整句听写** 隐藏识别出的整页文字。按词序输入，保留缩写中的撇号。判分忽略大小写和常见标点，首次答错会提示第一个不匹配的位置。

- 选择 **整本绘本** 可按阅读顺序连续练习，每轮最多 10 题，重复句型优先练习变化的词。书架上的 **听写练习** 可直接进入错题复习或生词本。
- 听音选词、字母拼词和键盘听写都会播放整页朗读。根据页面提示的句子序号找到遮词处，听单词在原句中的连读和重音。**慢速播放** 重播同一段。需要单独听发音时，点 **单词合成音**。
- **整句听写** 仍按停顿尝试定位原句，边界不清时播放整页。合成音轨会标注 **合成朗读**。没有可用音轨或页面时间点时，阅读器在本地合成完整句子并标注来源。
- **生词本** 用于练习收藏的词。**错题复习** 汇总答错、跳过或借助提示完成的题目，独立答对后移出。没有原页记录的旧词，会从当前绘本和读过的书中找图。**匹配页** 表示页面含有该词，可能与最初收藏的位置不同。未匹配的词仍保留。

扫描页需要英文 OCR。原文顺序、文字识别和时间点误差可能影响遮词和朗读。当前页没有合适原句时，可以换页或选择整本绘本。

键盘输入只在浏览器中核对，不调用麦克风或外部语音服务。详见[隐私说明](PRIVACY.md)。GitHub Pages 在线试读仅提供阅读功能。

### 和孩子一起聊故事

在 Python 或 Docker 阅读器中打开 **The Night Train → 故事互动**。整书朗读会暂停。可以在同一窗口翻页或随时返回阅读。

1. **读懂这一页**　第一题问 “What color is the train?”。点选答案，答错可以看提示再试。点「找依据」，请孩子指出图画或文字里的线索。
2. **聊故事**　试着想象火车的声音。点「我有一个想法」继续追问理由，或换个问题，和同伴轮流说。
3. **用英语说**　点词块拼出 “A red train.”，再选 “I see …” 或 “I think …” 说一句自己的话。

三本样书共 11 页配有专属问题。其他绘本根据当页识别出的英文词语和词组出题，线索不足时改为看图讨论。只用本地预设问题和限定词表。互动不录音，不发送或保存答案，不给开放回答打分。请家长先检查导入的绘本。[使用说明](docs/guide.zh-CN.md#故事互动) · [隐私说明](PRIVACY.md)

### 手机和平板安全录音

按[家庭 HTTPS 部署指南](docs/guide.zh-CN.md#家庭-https-录音)配置 Python 或 Docker，给每台设备安装并核对家庭证书。家长审批新设备并允许录音后，孩子在手机或平板浏览器打开 HTTPS 家庭地址，即可逐页跟读、回放和对比。家长管理端仍只在本机使用，录音不上传。

### 逐页跟读与录音对比

打开本地版 **The Night Train → 逐页跟读**。点「听原音」，听完当前页，自己再读一遍。配套朗读沿用所选语速。没有独立时间点或只有 PDF 的页面也能自主朗读。

**录音默认关闭。** 在本机顶栏「设备与录音」勾选「允许本书库所有读者在本页临时录音」。在运行服务的电脑用 [localhost](http://localhost:8766/) 或 [127.0.0.1](http://127.0.0.1:8766/) 打开阅读器。点「开始录音」，允许使用麦克风。停止后选「听自己」，或点「原音 → 我的录音」依次对比。普通局域网 HTTP 页面不能录音，公开试读页不使用麦克风。

每段最多 2 分钟，只保留当前页最新一段供回放。可随时删除，切页、完成、退出跟读或切到后台都会清除。点击「完成本页练习」才记一次，**阅读统计 → 跟读练习**可查看日期、书名、页码与次数。仅记录随家庭服务同步和备份，录音不上传。详见[隐私说明](PRIVACY.md)。

### 点读查词与生词本

在 Python 或 Docker 阅读器中，打开 **The Night Train**，轻点第一页的 **train**。整书朗读会暂停，单词卡会自动读出英文，显示「火车；训练」。关闭卡片后可点「继续听读」。小屏幕上也可以点「点读查词」从本页选词或手动输入。纯图片页可点「识别扫描页」，需先配置英文 OCR。

点 **＋ 加入生词本**，返回书架，选择 **生词本 → 开始复习**。先听发音，回想词义，再点「查看释义」。选「再练一次」保留到下一轮，选「已掌握」暂时移出待复习队列。每位读者的生词和掌握状态单独保存，随家庭服务同步、备份和恢复。

[离线词典](NOTICE.md#offline-english-dictionary--离线英汉词典)包含 ECDICT 常用词和词形。中文释义及美式合成发音不结合句子语境，未收录的词仍可发音和收藏。GitHub Pages 在线试读暂不含生词本。

### 家长如何制作有声绘本

1. 在本机版点右上角 **⚙ 管理 → ＋ 导入绘本**，拖入单本 PDF/MP3、**整个文件夹**（按同名自动配对），或直接拖入标准 `.osr.zip` / `.osr-cues.zip` 绘本包（见[绘本包规范](docs/book-format.md)）。仅有 PDF 也可直接上架，导入播放 MP3 无需 FFmpeg。
2. 如需 **自动对齐** 翻页时间：打开 **⚙ 管理 → 处理环境**，下载英文模型（如 `Base.en`），在 Windows x64 下可直接点击 **一键下载 Whisper 引擎**（或安装支持 Whisper 滤镜的 FFmpeg）；扫描页可在同一窗口一键下载英文 OCR 数据。也可在 **⚙ 管理 → 批量自动对齐** 中按级别一键排队自动对齐。
3. 选 **上架并制作**，再选「生成候选时间」或「手动标记」。若只想先读，点「仅上架」，以后从书内的「智能对齐」继续。
4. 点「试听前后句」核准首句起点，可用 ±0.1 秒微调。勾选「切页后自动试听」可连贯复核。第 2 页的重复问句从约 2.44 秒开始。
5. 用「下一待确认页」查漏，标记未朗读或存疑的页面，最后点「发布翻页」。只有已确认的时间生效。中途退出前请保存草稿。

[环境配置与故障排查](docs/guide.zh-CN.md#处理环境) · 下载只在本机家长主动操作时连接 Hugging Face，不发送书页、录音或学习记录。

![A-02 My Dog 的智能对齐与时间点复核界面](docs/media/review.png)

设备审批、阅读计划、备份和升级步骤见[使用指南](docs/guide.zh-CN.md)。升级前请停服并备份两个数据库。

## 参与项目

[贡献指南](CONTRIBUTING.md) · [行为准则](CODE_OF_CONDUCT.md) · [验收记录](docs/acceptance.md) · [更新日志](CHANGELOG.md)

公开问题与建议可使用 [Issue 模板](.github/ISSUE_TEMPLATE)。请勿公开漏洞细节或家庭数据，详见[安全反馈](SECURITY.md)和[隐私说明](PRIVACY.md)。

项目代码采用 [AGPL-3.0-only](LICENSE)。再分发前请查看[样书权属](docs/rights.md)及[第三方声明](NOTICE.md)。仅导入有权使用的绘本和音频。
