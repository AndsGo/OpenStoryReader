# Roadmap · 路线图

**v1.0.0** · [Published / 已发布](https://github.com/AndsGo/OpenStoryReader/releases/tag/v1.0.0) · Source and Docker recipes.

**v1.0.1** · First use / 首次体验。完善安装引导和部署对照，优化 PIN 设置、全部绘本、跨级搜索及播放按钮布局。

**v1.0.2** · [Live demo / 在线体验](https://andsgo.github.io/OpenStoryReader/) · 三本样书共 11 页，含英文合成朗读、自动翻页、语速和循环控制。Windows 免安装包与签名仍暂缓。

**v1.1.0** · Guided audiobook creation / 有声绘本制作向导。导入时检测环境，支持英文模型安装、逐页试听、校时和发布。

**v1.2.0** · Tap-to-hear vocabulary / 点读查词与生词本。支持本地发音、离线中文释义、按读者收藏与复习，词表和许可见 [NOTICE.md](NOTICE.md)。

**v1.3.0** · Read-aloud practice / 逐页跟读。按页试听、临时录音回放、原音对比和按读者统计。家长授权后才可录音，录音不随记录同步。

**v1.3.1** · Family HTTPS / 家庭局域网安全录音。Python 和 Docker 支持 HTTPS 阅读端，提供家庭证书生成工具与移动设备信任指南。

**v1.4.0** · Story activities / 绘本互动与故事讨论。逐页理解题、图文依据、同伴讨论、英语拼句和口头表达。预设提问在浏览器运行，不收集儿童回答。

**v1.4.1** · English by default with a Simplified Chinese switch / 多语言界面。书架、首次设置和[在线试读](https://andsgo.github.io/OpenStoryReader/)支持切换英文与简体中文，浏览器记住选择。保留绘本原文、朗读和词典中文释义。

**v1.5.0** · Word dictation / 单词听写。绘本按页或整本自动取词，支持听音选词、字母拼词、键盘听写、生词本练习和按读者复习错词。

**v1.6.0** · Story dictation / 绘本情景听写。原页遮词、单句页音轨和本地合成朗读，支持选词、拼词、键盘填空、整句听写及按原页复习。

**v1.6.1** · Unified Dictation / 听写练习。四种模式统一在原图上遮词或遮句，优先使用绘本音轨，按停顿尝试分句，旧错词和生词可匹配书页。

**v1.6.2** · Full-page audio for word dictation / 三种单词听写保留整页语境，慢速与错词复习沿用同一段，整句听写保留分句播放。

**v1.6.3** · Windows one-click updates / Windows 一键检查正式版、程序与家庭数据备份、隔离验证、失败回退和中断恢复。

**v1.7.0** · Zero-friction family setup / 免初始化上手（自动语言、默认书库、可选 PIN）、免 `ffprobe` 与批量文件夹导入、一键下载 OCR 与 Whisper 引擎、网页扫码局域网共享、大书库哈希缓存、Windows 托盘与免安装包自动发布。

**v1.7.1** · PIN-free UI & continuous reading flow / 彻底移除 PIN 简化界面；新增按级别/收藏/搜索结果的连续听读（上一本/下一本、自动连播与本数上限）与连续跟读跨书衔接。

**v1.8.0** · Book package spec & Warm Paper UI overhaul / 绘本包开放规范（`.osr.zip` / `.osr-cues.zip`）与打包校验工具链、网页一键导入导出；独立 `app.css` 语义变量与 `DESIGN.md`、夜间暖暗模式、真·沉浸大画幅阅读、大书库 60 本渐进加载与统一 `⚙ 管理` 菜单。

## Proposed directions · 后续提案

These are discussion topics without delivery dates. 以下是讨论方向，尚未确定交付日期。

| Version | Proposed focus | 方向与验证目标 |
| --- | --- | --- |
| Future | Scheduled review and goals | 间隔复习、每日目标和听写统计 |
| Future | Sentence timing | 支持人工复核并保存逐句录音时间点 |
| Future | Reading layout and accessibility | 改善小屏阅读与键盘操作，保留手动翻页 |

[Suggest a use case](.github/ISSUE_TEMPLATE/feature.yml) with public examples. 欢迎使用公开样书说明具体需求。
