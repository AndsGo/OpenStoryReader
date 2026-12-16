# OpenStoryReader 1.0.0 · 首次公开源码验收

本版仅含 Paper Harbour 第二版三本示例。六段合成语音对照结果和创作记录见 [rights.md](rights.md)。公开仓库不含本地历史报告、私人书库和家庭数据库。

从解压后的 source.zip 运行 packaging/prepare.py，按 [release.md](release.md) 构建并检查 Windows、wheel 和 Docker。安装 wheel 后从源码根目录执行 python -m unittest discover -s tests -v，检查跳过项。完整环境启用 OSR_TEST_GPU=1，指定 OSR_TEST_MODEL、浏览器和 OCR 工具。外部书库可选执行 python tests/check_library.py LIBRARY EXPECTED_COUNT，只记录汇总。

Record results and SHA-256 digests alongside each build, outside the source archive. Local verification does not authorize publication. See SECURITY.md for reporting availability.

## 2026-12-15 · 首次克隆后本地模拟 Linux CI

从根提交 8c342cb 独立克隆，使用 Git 中的 94 个文件。Ubuntu 24.04.4 LTS（WSL2）、Python 3.12.3、新虚拟环境、FFmpeg 6.1.1、Playwright 1.66.0 和 Chromium Headless Shell 160。系统库及浏览器单独准备，未执行 GitHub 托管 runner、Actions 下载步骤或 sudo 安装。仅本地验证。

- 运行 python packaging/prepare.py 后用 python -m pip install ".[dev]" 安装。pip check 通过。Linux wheel 包含 46 项，内嵌源码 94 项与构建输入一致。从临时目录启动已安装的 openstoryreader，核对首页、许可、隐私、源码下载、3 本样书的 11 个阅读页、6 个时间点和两条音频的 HTTP 分段响应。
- python -m unittest discover -s tests -v 首轮用时 51.806 秒。Linux 共发现 29 项，26 项通过，3 项按条件跳过，无失败。跳过 test_real_gpu、test_gpu_alignment、test_real_ocr_whisper。独立 Windows 补测使用 Edge、本地模型、GPU、Windows OCR 和 Tesseract，29 项全部通过，耗时 106.031 秒。Linux 未验证 GPU 推理。
- 复现从空目录直接 pip install . 缺失内嵌源码及声明。中英文安装步骤已补充 prepare.py。工作流增加依赖检查及安装后五个文件的逐字节比较。actionlint v1.7.7 通过。首次执行请始终按 README 顺序准备再安装。

- 复跑发现 test_web_management 偶发超时。首次启动异步读取权限后会自动弹出 PIN 设置框，原测试可能提前点击背后的按钮。测试助手改为等待权限初始化写入设置按钮文字，再判断对话框是否已打开。未改动应用权限逻辑。
- 最终复验从 b29ec31 在 Linux 文件系统重新克隆，安装后依赖检查、五个内嵌文件比较、wheel 的 94 项源码比对、命令行启动与三本样书 HTTP 验证通过。Linux 26 项通过、3 项条件跳过，55.530 秒。书库管理另连续复测 5 次通过。Windows 29/29 通过，101.325 秒。以上为本地模拟结果，未运行云端 Actions。

## 2026-12-15 · v1.0.0 本地发布验收

构建提交 fc6b802cb46c5c51aebe9df7e635800814112a45。后续验收文档提交不属于该批产物。未公开发布。

- Windows x64 ZIP 1152 项，wheel 46 项，源码 94 项。解压启动后用 Edge 验证 PIN、阅读、同步、连续天数、备份和恢复预览、源码与声明下载。安装 wheel 后 29/29 通过，101.643 秒。含 OCR、Whisper、GPU 对齐。六段示例朗读复测均通过。
- Ubuntu 24.04 WSL2 从源码包重建 wheel，依赖与声明核验通过，命令行启动后验证三本样书、11 个阅读页与两条音轨的分段请求。26 项通过，3 项设备和模型相关测试按条件跳过，56.306 秒。actionlint 通过。
- 实际书库只读 HTTP 验收通过 2492 本、32165 个时间点。逐本核对页序、时间表和音频开头，37 个书架抽检首中末页。未逐页听校。家庭数据测试使用临时库。
- Docker Compose 双入口与重建后档案、目标、授权保留通过，SQLite 完整性正常。以非 root 运行，pip check 通过。Docker 源码 ZIP 压缩字节不同，解压后 94 项内容一致。镜像仅本地使用，ID 见 docker-image.txt。
- 核对 32 个原生文件、9 份原生声明文件、11 项 Windows 锁定依赖与 SBOM、14 份上游源码哈希、87 个 Debian 包及 61 组源码版本。pip-audit 未报告锁定 Python 包的已知漏洞，未覆盖系统库。8 项 SHA-256 独立复算通过，错误镜像 ID 与未签名程序均被拦截。
- 对外发布仍需样书授权、原生组件和源码提供方式签核、私密反馈实测及可信签名。未在全新 Windows 机器上复验。Docker 仅交付构建配方。

## 2026-12-15 · Windows 隔离复验 · 6385c54

Windows 11 x64 本机已装 VC++ 14.44.35211.0。沙盒与 Hyper-V 未启用，未改变系统设置。仅应用子进程使用 System32 PATH、临时用户目录与临时数据目录，找不到 python.exe、ffmpeg.exe 或 ffprobe.exe。外部自动化使用 Python 和 Edge。不能据此认定全新系统或无 VC++ 验收通过。

原包 fc6b802 与新版均通过 3 本选书和 11 页显示。新版检测到两条 MP3 解码后的非静音信号。以媒体时钟测得 Pip Sets Sail 自动翻页 1.771 / 3.628 秒，对照 1.586 / 3.376；The Night Train 为 2.674 / 4.803 秒，对照 2.440 / 4.780。4 次顺序正确，延迟约 0.023–0.252 秒。末页手翻及纯 PDF 前后翻页正常。未测试实体扬声器或人工听校。

原生导入表显示 CPython 和 MuPDF 依赖 vcruntime140.dll、vcruntime140_1.dll、msvcp140.dll。新增 StartReader.cmd，正常环境可调用程序，模拟缺失检查目录时提示官方运行库并返回 2。未模拟 Windows 加载器。沙盒配置已生成并核对断网、只读映射及校验值，损坏 ZIP 拒绝运行。沙盒内启动及听校待实机执行。

新版 ZIP 1153 项，SHA256 bc3805b1188dd72ac8bb444a88f030e2f56cd89b297b8d5a82186150ff1e54a9。仅重打 Windows 与对应源码，未签名。本机 Reader.wsb 仅在指定目录有效，移动后按 docs/release.md 重新生成。配置与 SandboxInput 仅供本地测试，不纳入源码。

### 2026-12-15 · Reader.wsb 再次检查

Windows 11 专业版 10.0.26300 的 Windows 沙盒功能仍为禁用（Containers-DisposableClientVM，InstallState 2），未找到 WindowsSandbox.exe 或 wsb.exe。未启动来宾系统。已核对 Reader.wsb 的只读映射、断网和剪贴板禁用设置。映射目录仅含 reader.zip、expected.txt、guest.cmd，安装包和脚本与交付副本一致，SHA256SUMS 四项通过。

本次未执行无 Python、VC++、FFmpeg 环境下的启动、选书、朗读和自动翻页测试。上一轮仅为本机受限 PATH 验证。保留 6385c54 构建，未重新打包。启用沙盒后先检查来宾系统实际 DLL 状态，再分别记录运行结果。

12 月 15 日后续进展：已获管理员授权，DISM 启用 Windows 沙盒及所需组件，返回 3010。功能状态已变为 1，系统仍标记 RebootPending。未自动重启。交付清单 4 项及映射的 ZIP、脚本复核通过。待重启后运行 Reader.wsb，来宾环境测试尚未执行。

## 2026-12-15 · Reader.wsb 实机结果与 Windows 补包

1. 通过 Reader.wsb 启动沙盒（来宾 10.0.26100）。使用 Windows Sandbox CLI 的现有登录会话运行映射 ZIP 中的 EXE。仅额外共享独立的工具目录和临时结果目录。原包 6385c54 哈希吻合。PATH 未发现 Python、FFmpeg 或 ffprobe，System32 无三个必需 VC++ DLL。StartReader.cmd 提示缺少 vcruntime140.dll。直接运行 EXE 在加载包内 python313.dll 时退出。零依赖完整程序验收失败。
2. 仅在该沙盒内运行经微软签名验证的 VC++ x64 14.44.35211.0 安装器。最低运行库就绪后，原 EXE 能启动，进程加载包内 Python 和系统三个 VC DLL，报告三本书。Edge 选中 Pip Sets Sail，点击听读后播放器从 0 到 3 秒，页面由 1/3 自动推进至 3/3。未单独捕获第二页、实际声音或安装器最终退出码。未安装 Python 或 FFmpeg。因宿主 C 盘空间紧张，已关闭本次沙盒。
3. Windows 补包 f530927 的 StartReader.cmd 在缺少 DLL 时另开 ReadSamples.html，仅限三本内置样书。完整程序仍需 VC++。新 ZIP 含 1154 项，CRC、离线网页生成结果和内嵌源码一致。沙盒外用 Edge 断网打开从 ZIP 单独提取的 HTML，11 页渲染通过，两条音轨检测到非静音信号。媒体时钟四次切换分别为 1.848、3.440、2.664、5.045 秒。手动第 4 页和纯 PDF 前后翻页通过。未复测新包沙盒自动启动或扬声器听感。
4. 新 ZIP SHA256 cf7d115540e2342c50474229e33f799c1cb0db4f8a4903682d55640d4d1e5f3a。仅本地测试，未签名，未打包微软运行库。待系统盘空间充足后用同批次 Reader.wsb 复验。

## 2026-12-15 · f530927 断网沙盒复验

用本批 Reader.wsb 启动全新实例，额外映射空结果目录写入启动日志。ZIP 哈希及映射脚本核对通过。来宾 PATH 未找到 Python、FFmpeg、ffprobe，System32 缺少 vcruntime140.dll、vcruntime140_1.dll 和 msvcp140.dll。未安装任何运行库。StartReader.cmd 提示完整版缺少依赖，返回 2，同时成功在 Edge 打开 ReadSamples.html。该结果仅验证离线试读。

- Pip Sets Sail 播放时观察到 1/3、2/3、3/3，结束时显示 0:05。
- The Night Train 播放依次显示红车、绿灯、夜景，结束停在 3/4。手翻第 4 页显示 Good night!。
- Lantern Steps 逐页手翻 1 至 4，数灯页序正确，无音频控件。

三本共 11 页、四次自动翻页均观察到。仅验证播放进度、浏览器音频指示和页序，未录制或听校实际声音，未测沙盒内毫秒级误差。未发现需要修改的试读故障，保留原包。测试后已关闭沙盒。

## 2026-12-15 展示与社区材料验收

- Windows 使用安装后的 wheel 运行 29 项测试，全部通过。Ubuntu 24.04 从源码包运行 29 项，26 项通过，3 项因 GPU 或 Windows OCR 环境跳过。工作流通过 actionlint。
- 使用内置 Paper Harbour 样书在 Edge 录制。演示中《The Night Train》从第 1 页自动翻到第 2、3 页，再手动查看第 4 页。GIF 经过剪辑且无声。复核界面使用手工输入的示例时间点。
- 本地检查 Markdown 相对链接、Issue 表单结构、媒体校验值和源码包文件清单。Windows 程序内嵌 7 种尺寸的图标。
- 本轮未在线提交 Issue 或 PR，未在 GitHub 预览，Docker 引擎未启动，未重建镜像。此轮不改变签名、再分发审查及全新 Windows 环境复验状态。

## 2026-12-16 首次公开前审查

以 456a308 为基线，仅调整打包检查、工作流和文档。使用 Git 索引导出的干净目录。发布状态为暂缓公开。

- 115 个路径与源码清单和 Docker 允许列表一致。扫描可达历史文件的本机路径及常见凭据模式，未命中。模拟额外静态文件时构建拒绝，正常包逐文件比对。actionlint 1.7.7 与新增清单步骤在本地通过。未上传或运行托管工作流。
- Windows 安装 wheel 后运行 29 项全部通过，含真实 OCR、CPU 与 GPU 对齐。Base.en 为基准。另以 Tiny.en 运行，27 项通过，两个对齐用例末句均得到 4.00 秒，原音为 4.7801 秒。保留原断言和人工复核要求，本轮未改变算法。Ubuntu 24.04 从源码包安装，补齐本地 FFmpeg 的 PulseAudio 库路径后 26 项通过，3 项 GPU 或 Windows OCR 用例跳过。
- 外部书库只读核对 2492 本、32165 个时间点，核对音频开头，37 个书架抽查首中末页。未逐页听校。家庭数据用临时库。
- 六句样书合成音轨复核全部通过。解压免安装包实测 EXE、源码下载、书目及两条音轨。Edge 离线试读两本自动翻到第 3 页，第二本手翻第 4 页，纯绘本手翻 4 页。未人工听音，未重跑全新 Windows。
- Windows 锁定的 11 个包经 pip-audit 未报告已知漏洞。校验 SBOM、许可文件、14 份上游源码归档、32 个 DLL/PYD 的来源和哈希，其中 CPython 27、PyMuPDF 3、MarkupSafe 和 psutil 各 1。扫描范围不涵盖全部原生和系统漏洞。
- Docker 本地构建及 Compose 临时项目通过。双端口未认证均返回 401，认证后可访问。非 root 进程、健康检查、容器重建后临时卷标记、三本书和两条音轨通过。提取 87 个系统包、61 个源码版本的索引及声明。仅分发配方。
- 源码、wheel、Windows ZIP 校验通过，生成八项摘要。未签名，权属、组件再分发签核、私密反馈渠道及可信签名仍见 [发布清单](release.md)。本地技术检查不能代替权利人确认。

## 2026-12-16 源码与构建配方专项复核

- 样书生成脚本在独立空目录生成 10 个文件，全部与原文件逐字节相同。三份 PDF 作者均为 OpenStoryReader project。六句重新合成比对通过。展示素材按 media.sha256 校验。权利人确认另行留档。
- 核对 Docker 配方中的 4 个运行依赖版本及许可声明，范围见 [NOTICE](../NOTICE.md)。不附镜像或第三方安装包。Windows 交付和签名暂缓。
- 使用隔离的模拟授权记录验证源码检查，覆盖未确认、缺联系方式、模拟完成及 Windows 仍未签核。真实记录保持待确认。未向任何外部渠道发送消息。
- 从干净索引导出本地候选源码，检查 115 个文件、Compose 配置和本地镜像内嵌源码。专项复核未改变阅读业务逻辑。最终签核后重新执行发布检查。

## 2026-12-16 原创授权确认后的源码候选包

本次更新取代上节的待确认状态。项目发起人已授权原创资源按 AGPL-3.0-only 发布。源码检查核对授权记录、两份素材清单的组合指纹、依赖清单和渠道选择。隔离副本中取消授权、取消渠道选择或改动清单均应拒绝生成。GitHub 私密漏洞报告待仓库公开后启用并实测，当前未收发报告。Windows 仍暂缓。

## 2026-12-16 首次公开

- 在已有的空公开仓库建立独立根提交 c296f83。与 SHA-256 为 6e335f7f7dea7a09c8c92edf0eee74f41f4cdeb19f880075497a25cdafdec83c 的候选包逐文件核对 115 项，无父提交。发布说明和安全入口随后更新。
- GitHub 已启用私密报告。核对 API 状态、公开页面按钮和登录跳转。未以独立账号提交报告，维护者通知和私密回复待核验。
- [首次托管测试](https://github.com/AndsGo/OpenStoryReader/actions/runs/49705682795) 与后续发布提交分别保留运行记录。Windows 包和签名继续暂缓。

### v1.0.0 发布后核验

- [正式版本](https://github.com/AndsGo/OpenStoryReader/releases/tag/v1.0.0) 指向 a4079fbed78186bffbd66805c9b5a1b4f49c6352。相对首次提交仅更新公开说明、安全入口及记录。匿名克隆核对了独立根提交。
- 首次提交和[发布提交的 Actions](https://github.com/AndsGo/OpenStoryReader/actions/runs/49705851748) 均通过。每次 29 项中 26 项通过，3 项因 GPU 或 Windows OCR 等条件跳过。另见[标签运行记录](https://github.com/AndsGo/OpenStoryReader/actions/runs/49706121517)。
- 从发布附件 source.zip 的内容构建 Docker，Compose 配置通过。镜像内嵌源码和标签均与附件中的 115 个文件逐一一致。未发布镜像或 Windows 程序。
- 通过公开链接匿名取回两个附件，均与上传前一致。下列摘要仅适用于手工上传的 source.zip，GitHub 自动生成的归档另有封装。

```text
0b4b56caf2b5d68e22cbd8f4e67e647eee98ee2539a651799d5f7ee7feb3a638  source.zip
```

## v1.0.1 · 2026-12-16 首次使用

- GitHub 简介及 17 个 Topics 已配置。两种语言的首页提供源码下载、虚拟环境命令、试读步骤和部署能力对照。没有发布 Windows 包或镜像。在线体验计划在 v1.0.2 实施。
- 复现首次设置弹窗阻塞档案加载后书架报错。修正后取消 PIN 可看三本样书，重新设置后可进入书库选择。首次设置不再提前渲染未初始化的档案。
- 多级书架默认全部绘本。在第一级搜索 night 可找到第二级的 The Night Train，清空搜索恢复第一级。最近阅读、收藏保留原筛选范围。
- Edge 视口检查覆盖 1366×768、1280×720、1024×768、768×1024、390×844、375×667 和 844×390。1366×768 下样书播放键从视口外移到 y=697–741。高度不超过 710 的短屏优先展示播放控件。未实测实体移动设备。
- Windows 首轮 29 项通过，含 GPU、OCR、转写、手动对齐和翻页。只读回归 2492 本、32165 个时间点，37 个书架抽查首中末页。未逐页听校。书库及私人数据不随源码提供。

## v1.0.2 · 2026-12-16 在线体验

- [Pages 部署](https://github.com/AndsGo/OpenStoryReader/actions/runs/49740430807) 使用独立 gh-pages 分支 8002949。匿名取回 HTTPS 首页、图标、11 张单页和 3 条音轨，16 个公开文件与本地一致。分支另含 .nojekyll。仓库 Website 和双语首页指向[在线试读](https://andsgo.github.io/OpenStoryReader/)。
- 新增 test_pages。在本地生成版本和公网分别用 Edge 自动播放 Pip Sets Sail、The Night Train、Lantern Steps，检查 3、4、4 页的顺序和图片，覆盖末页、手动前后页、返回书架、单页循环和切换语速。在线版包含 Good night! 和 Lantern Steps 英文合成朗读。原本地版保留静默末页和纯 PDF 样书。
- 检查 1366×768、768×1024、390×844、320×568、568×320 及 844×390 视口。用模拟触摸事件验证滑动翻页。未实测实体手机、平板或人工听校。首轮测试中动态求值受页面安全策略限制，改用现有轮询助手后通过。
- 只读书库回归 2492 本、32165 个时间点、37 个书架抽样通过。私人资料不进入站点。Windows 程序和镜像不随版本发布。
- Windows 重新运行全部 30 项通过，含真实 OCR、GPU、转写与新加入的试读页测试。

## v1.1.0 · 2026-12-16 有声绘本制作向导

- Windows 本机完整验收 32 项通过，包含 Edge 浏览器、真实英文 OCR、CPU 与 GPU 转写、手动标记、草稿重开、复核发布及自动翻页。样书前三页候选起点分别与 0、2.44、4.78 秒比对，容差 0.12 秒，末页标为未朗读。
- 可写书库检查 PDF 单独导入、分开添加 MP3、移除音轨、仅上架与上架并制作。检查待确认页跳转、时间微调和未完成时禁止发布。在 390×844 浏览器视口测试环境设置和下载失败后重试，未使用实体手机。
- 自动化用替代数据测试网络失败、截断、超长、摘要错误、保留同名文件、保存选择和重新检测。另在隔离临时目录从固定版本实际下载 tiny.en（77,704,715 字节）及 base.en（147,964,211 字节），均通过 SHA-256 校验。模型不随源码发布。
- 原书库只读回归通过，共 2,492 本、32,165 个时间点，按 37 个书架抽样。没有改写书库或重新逐页听校。在线试读与只读容器不开放制作入口。

## v1.2.0 · 2026-12-16 点读查词与生词本

- Windows 本机 36 项全部通过。含真实 OCR、CPU/GPU 音频对齐、逐页复核、自动翻页、家庭权限、设备同步、备份恢复、导入与静态试读回归。
- 三本样书共 11 页均能提取词框并返回中文释义，覆盖原生单页、左右和上下拆页。测试倒转半页的坐标，使用内置样书栅格化页面验证按需英文 OCR。验证本地 WAV 有非静音采样，浏览器播放时间前进，点读时原朗读暂停。Docker 断网实测 train 返回中文释义与英文音频。
- Edge 触控模拟检查点击、切页、发音、收藏、隐藏与揭示释义、再练、掌握、重载和移除。核对 1366×768、768×1024、390×844、568×320 下图片与点读层尺寸。用浏览器独立会话测试手机收藏后平板同步。不代表实体设备实测。
- 旧版临时数据库及浏览器记录验证学习时长、阅读进度与收藏保留，新增生词按读者隔离，受限设备不能为其他读者写入。恢复不含生词表的备份后生词为空，恢复新备份后掌握状态保留。未使用私人家庭数据库。
- 外部书库只读检查 2,492 本、32,165 个时间点和音频片段。37 个书架各取一本首、中、末页，共 111 页，其中 108 页直接提取英文词框。4,773 次单词出现中 4,444 次命中离线词典（约 93.1%）。统计包含重复词，不代表逐词语义或发音准确率。未重写原书库、逐页人工听校或上传私人资料。
