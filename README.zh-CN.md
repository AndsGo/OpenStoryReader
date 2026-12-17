<p align="center"><img src="docs/media/logo.png" width="104" alt="OpenStoryReader"></p>
<h1 align="center">OpenStoryReader</h1>
<p align="center">让 PDF 绘本跟着 MP3 朗读自动翻页。</p>
<p align="center"><strong><a href="https://andsgo.github.io/OpenStoryReader/">▶ 在线体验三本有声绘本 · 无需安装或注册</a></strong></p>
<p align="center"><a href="README.md">English</a> · <a href="docs/guide.zh-CN.md">使用指南</a> · <a href="CHANGELOG.md">v1.6.0 发布说明</a> · <a href="ROADMAP.md">路线图</a></p>

[![Release](https://img.shields.io/github/v/release/AndsGo/OpenStoryReader)](https://github.com/AndsGo/OpenStoryReader/releases/latest)
[![Reader tests](https://github.com/AndsGo/OpenStoryReader/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/AndsGo/OpenStoryReader/actions/workflows/test.yml)
[![AGPL](https://img.shields.io/badge/license-AGPL--3.0--only-green)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-blue)](pyproject.toml)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED)](compose.yaml)
![Local-first](https://img.shields.io/badge/local--first-24624c)

导入绘本和朗读，手动标记每页的开口，或用本机 Whisper 生成候选时间。复核发布后，孩子可以在电脑、手机或平板上一页一页跟着听。书库和阅读记录保存在家里，无需云端账号。

**界面语言** 本地版和[在线试读](https://andsgo.github.io/OpenStoryReader/)均默认显示英文。在书架顶部或首次设置窗口，打开 **English** 下拉菜单并选择 **简体中文**。页面会刷新，当前浏览器会为这个访问地址记住选择。阅读时先返回书架，待同步完成后再切换。绘本原文、朗读和词典中文释义保持不变。

在线试读含 11 页英文合成朗读，支持自动翻页、调速和单页循环，不保存进度。下方动图和截图来自 v1.4.1 本地版的简体中文界面。

![从最近阅读选择夜班火车，自动翻两页后手动查看结尾](docs/media/demo.gif)

*动图来自真实操作，已压缩等待时间，不含声音。火车在第 3 页到家。第 4 页的「Good night!」没有朗读，可以手动翻看。*

## 先听一本样书

下载 [source.zip](https://github.com/AndsGo/OpenStoryReader/releases/latest/download/source.zip) 并解压，在含 pyproject.toml 的目录打开终端。需要 Python 3.11 或更高版本。三本样书试读无需安装 FFmpeg、OCR 或模型。暂不提供 Windows 免安装包或预构建镜像。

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

**制作绘本**　去掉启动命令末尾的 `--root src/openstoryreader/examples` 再运行，设置家长 PIN 并选择空目录。导入 MP3 需要 ffprobe。没有时间表时可以手动翻页。

**家庭阅读**　先在电脑制作，再按[家庭部署指南](docs/guide.zh-CN.md#docker-compose-只读书库与学习数据卷)把书库挂载到 Docker。阅读端默认 8767，管理端默认 8768。

## 孩子如何阅读

| 接着上次读 | 跟着朗读翻页 |
| --- | --- |
| ![最近阅读中的三本样书和各自进度](docs/media/shelf.png) | ![火车绘本第 2 页及朗读控制区](docs/media/reading.png) |
| 每个孩子都有独立档案，分别保存收藏和阅读进度。 | 上下拼版和左右拼版都可以拆开读，还能单页重复和调整语速。 |

### 绘本情景听写

在安装版打开 **Pip Sets Sail**，选择 **情景听写 → 情景 · 当前页 → 开始听写**。看原图、听原句，选择单词、拼字母或用键盘填空。页面中识别出的同一个答案会一起遮住。选择 **情景 · 整本** 可按阅读顺序连续练习，每轮最多 10 题，优先练重复句型中变化的词。

- **进阶 · 整句听写** 隐藏识别出的文字，按词序检查整句。忽略大小写、多余空格和常用标点，缩写中的撇号需保留。首次答错时提示第一个不匹配的位置并慢速重播，再次提交后可对照原文。
- 从书架进入 **单词听写 → 情景错题复习**，回到原图和原句。答错、跳过或借助提示完成的题目会保留到独立答对。整句错题仍按整句练习，普通错词本单独保留。
- 有可用起止时间的单句页播放书中音轨。多句页、时间点不完整或只有 PDF 时，按原文在本地生成英文语音并标注 **合成朗读**。页码按阅读器顺序显示。全程无需麦克风。

扫描页需要英文 OCR。带标点的英文短句效果较好，长句、含数字的句子或残句可能跳过。文字识别、排版和时间点误差会影响遮词和播放。没有可用原句时可换页或使用单词听写。GitHub Pages 仅提供在线试读。

### 单词听写

在安装版中打开 **The Night Train → 单词听写 → 整本绘本**，选择 **听音选词、字母拼词或键盘听写**，点击 **开始听写**。每轮随机抽取最多 10 个不重复的单词，可重听或慢速播放本地合成发音。键盘听写按回车检查，忽略大小写。

- 想练习一页的内容，可选 **当前书页**。程序按阅读页提取英文，扫描页需要本地英文 OCR。系统通过词典和常见署名格式过滤单词，仍可能混入人名或识别错误，请家长先检查导入的绘本。
- 在绘本中通过 **点读查词 → 加入生词本** 收藏单词。回到书架，选择 **生词本 → 生词听写**，也可直接点击 **单词听写**。
- 答错、跳过或使用提示的词会进入当前读者的 **错词复习**。独立答对后移出，可在成绩页立即重练，或稍后从书架继续。听写不改变生词本的掌握状态。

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

**录音默认关闭。** 家长解锁后，在「设备与 PIN」勾选「允许本书库所有读者在本页临时录音」。在运行服务的电脑用 [localhost](http://localhost:8766/) 或 [127.0.0.1](http://127.0.0.1:8766/) 打开阅读器。点「开始录音」，允许使用麦克风。停止后选「听自己」，或点「原音 → 我的录音」依次对比。普通局域网 HTTP 页面不能录音，公开试读页不使用麦克风。

每段最多 2 分钟，只保留当前页最新一段供回放。可随时删除，切页、完成、退出跟读或切到后台都会清除。点击「完成本页练习」才记一次，**阅读统计 → 跟读练习**可查看日期、书名、页码与次数。仅记录随家庭服务同步和备份，录音不上传。详见[隐私说明](PRIVACY.md)。

### 点读查词与生词本

在 Python 或 Docker 阅读器中，打开 **The Night Train**，轻点第一页的 **train**。整书朗读会暂停，单词卡会自动读出英文，显示「火车；训练」。关闭卡片后可点「继续听读」。小屏幕上也可以点「点读查词」从本页选词或手动输入。纯图片页可点「识别扫描页」，需先配置英文 OCR。

点 **＋ 加入生词本**，返回书架，选择 **生词本 → 开始复习**。先听发音，回想词义，再点「查看释义」。选「再练一次」保留到下一轮，选「已掌握」暂时移出待复习队列。每位读者的生词和掌握状态单独保存，随家庭服务同步、备份和恢复。

[离线词典](NOTICE.md#offline-english-dictionary--离线英汉词典)包含 ECDICT 常用词和词形。中文释义及美式合成发音不结合句子语境，未收录的词仍可发音和收藏。GitHub Pages 在线试读暂不含生词本。

### 家长如何制作有声绘本

1. 在本机 Python 版进入家长模式，选择自己的可写书库。点 **＋ 导入绘本**，一起或分开添加 PDF 和对应的 MP3，核对书名、系列、拆页和朗读来源。仅有 PDF 可直接上架。
2. 查看自动检测结果。导入 MP3 需要 ffprobe。**环境与模型 → Base.en → 下载并安装 → 保存设置** 可启用英文模型。自动处理还需要支持 Whisper 的 FFmpeg，扫描页另需英文 OCR。也可离线指定已有模型。
3. 选 **上架并制作**，再选「生成候选时间」或「手动标记」。若只想先读，点「仅上架」，以后从书内的「智能对齐」继续。
4. 点「试听前后句」核准首句起点，可用 ±0.1 秒微调。勾选「切页后自动试听」可连贯复核。第 2 页的重复问句从约 2.44 秒开始。
5. 用「下一待确认页」查漏，标记未朗读或存疑的页面，最后点「发布翻页」。只有已确认的时间生效。中途退出前请保存草稿。

[环境配置与故障排查](docs/guide.zh-CN.md#处理环境) · 下载只在本机家长主动操作时连接 Hugging Face，不发送书页、录音或学习记录。

![夜班火车第 2 页的手动时间点复核界面](docs/media/review.png)

设备审批、阅读计划、备份和升级步骤见[使用指南](docs/guide.zh-CN.md)。升级前请停服并备份两个数据库。

## 参与项目

[贡献指南](CONTRIBUTING.md) · [行为准则](CODE_OF_CONDUCT.md) · [验收记录](docs/acceptance.md) · [更新日志](CHANGELOG.md)

公开问题与建议可使用 [Issue 模板](.github/ISSUE_TEMPLATE)。请勿公开漏洞细节或家庭数据，详见[安全反馈](SECURITY.md)和[隐私说明](PRIVACY.md)。

项目代码采用 [AGPL-3.0-only](LICENSE)。再分发前请查看[样书权属](docs/rights.md)及[第三方声明](NOTICE.md)。仅导入有权使用的绘本和音频。
