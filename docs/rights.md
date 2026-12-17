# Paper Harbour · 创作与再分发记录 · 2026-12-15

为验证单页、重复问句和上下计数三种阅读流程，按维护者请求在本次 Codex 会话中新编英语短句并用几何路径绘制帆船、火车和灯。完整脚本、逐句定稿及画面坐标见 packaging/make_samples.py 的 BOOKS 和 scene。没有导入外部绘本、图片、录音或克隆音色。旧样书缺少创作底稿，禁止把含旧素材的本地 Git 历史作为公开导出。只用核准的 source.zip 建立干净发行树。

|第二版编号|作品与页序|原音重合成核对起点，秒|相关系数|
|---|---|---|---|
|DEMO-0001|Pip Sets Sail 单页|0 / 1.5864 / 3.3762|.99784 / .99909 / .99938|
|DEMO-0002|The Night Train 左右|0 / 2.4403 / 4.7801|.99810 / .99816 / .99839|
|DEMO-0003|Lantern Steps 上下|纯 PDF|无|

第二本 Good night! 手动查看。两本有声版逐句用 eSpeak NG 1.52.0 内置 en-us，单声道 22050 Hz 16 位，每句后加 200 ms 静音，按累计采样数生成秒数。FFmpeg 8.1 Gyan full build 用 libmp3lame 64 kbps 编码。生成环境 Windows x64、Python 3.13.7、PyMuPDF 1.28.2、espeakng-loader 0.2.4，espeak-ng.dll SHA256 646D387ACBC7AC2AA45E3625AA00A6835AE5D446FF8B0748298C3900B4DDE258。

在隔离环境安装上述工具、numpy 和 scipy，运行 python packaging/make_samples.py build/new-review（目标须不存在）。逐文件与 src/openstoryreader/examples/books 对比，十个哈希见 packaging/assets.sha256。运行 python packaging/verify_voice.py 验证随包六段音频。引擎、音色数据及编码器不随包提供。[eSpeak NG](https://github.com/espeak-ng/espeak-ng#license) 有独立许可。[GPL 第 2 节](https://spdx.org/licenses/GPL-3.0-only.html) 对输出是否构成受覆盖作品有条件限制，不能从引擎许可推定全部输出权属。保留 AI 辅助创作说明，无独占性承诺。

## 源码与 Docker 配方 / Source and recipes

此次只提供项目源码、随附素材和构建配方。授权范围以 packaging/assets.sha256 和 packaging/media.sha256 所列内容为准。三本样书的 PDF 作者字段是项目名，引用标准 Helvetica-Bold。合成录音来自通用音色。图标和截图来源见 [展示记录](media/README.md)。文件一致性可复验，权利归属需由发布主体确认。

- [x] 样书授权 / Rights approval — 2026-12-16，项目发起人明确确认按 AGPL-3.0-only 授权发布原创资源，包括三本样书的文字、图形、合成朗读、时间表、Logo、图标、截图及演示中的可授权部分。第三方材料沿用各自许可。

  清单指纹为 assets.sha256 与 media.sha256 按此顺序拼接后的 SHA-256。

  v1.4.1 英文 README 新增三张英文界面截图和一段演示动图，仅使用上述样书及临时档案。中文展示素材保持不变。

  Approved manifests SHA-256 = 63fa14496e2ef6722e86dedf01e3237c1d80e66074d604e01c5ca4631bfcfb14

- [x] 依赖清单 / Dependency inventory — 已核对 [运行依赖和分发范围](../NOTICE.md)。本次不附依赖安装包、基础镜像、构建出的镜像或程序。保留现有许可及声明。
- [x] 渠道选择 / Reporting plan — 2026-12-16 已启用 GitHub 私密漏洞报告，入口见 [SECURITY.md](../SECURITY.md)。独立账号收发验证见发布清单。

只在对应证据齐备后将条目改为已选中。素材、许可、配方或渠道变更后重新核对相关项。公开文件不附私人证据。

## Windows 二进制 / Deferred

- [ ] 核准 Windows 原生组件、许可、构建选项和对应源码可获取性。
- [ ] 完成可信签名、时间戳和最终签名包的干净系统复验。

## v1.0.2 在线样书

按项目发起人的在线发布指示，仅将上述已授权的 Paper Harbour 第二版三本原创样书的 11 页画面、文字和图标用于 GitHub Pages。使用 packaging/make_samples.py 的合成函数及 eSpeak NG 1.52.0 en-us 音色生成三条独立 MP3，每句后留 0.5 秒，起点按累计采样数计算。脚本见 packaging/pages.py。未引入其他作品或真人音色。页面及原创素材可授权部分沿用 AGPL-3.0-only。桌面版样书清单和素材未变。
