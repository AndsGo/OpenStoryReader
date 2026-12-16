# v1.0.0 首次公开清单 / Source and Docker recipes

只发布源码树或同内容的 source.zip、SHA-256 和构建说明。Dockerfile、compose.yaml、依赖声明和样书都在树内。暂缓 Windows 包和签名。排除 wheel、依赖归档、容器镜像、Git 历史、私有书库、口令和本地复验附件。

- [x] 按 [授权记录](rights.md) 核对生成脚本、样书及展示素材校验值。
- [x] 2026-12-16 项目发起人确认原创资源按 AGPL-3.0-only 发布，范围及清单指纹见 [授权记录](rights.md)。
- [x] 依据 [许可说明](../NOTICE.md) 对照 Docker 锁定的四个包及镜像元数据。仅交付构建配方，保留项目许可和第三方声明。
- [x] 已在 [SECURITY.md](../SECURITY.md) 列出 GitHub 私密漏洞报告入口。
- [x] 从干净源码运行 python packaging/prepare.py --public-source，核对授权、素材清单指纹、依赖记录和渠道选择。
- [x] [v1.0.0](https://github.com/AndsGo/OpenStoryReader/releases/tag/v1.0.0) 已于 2026-12-16 发布。匿名下载 source.zip 和 SHA256SUMS 与本地一致，标签对应 a4079fb。

Only source and Docker build recipes are in scope. Run python packaging/prepare.py --public-source before export. Windows signing is deferred.

### 仓库公开后 / After the repository becomes public

- [x] 2026-12-16 已确认 GitHub API 返回 enabled=true，公开页面显示报告按钮，未登录访问转到登录页。
- [ ] 核对维护者通知设置。用独立普通账号提交无敏感信息的测试报告，核验可见范围、收件和私密回复，记录日期。

## Deferred full binary procedure

Use a clean checkout without user files. Review git status and the complete packaging/source.txt list. Update the list and the Docker context allowlist together for new source files. Inspect asset provenance before intentionally updating packaging/assets.sha256. Never build from a personal library.

1. Install a clean build environment with setuptools, wheel and the README developer dependencies. Run python packaging/prepare.py before building. Run python -m pip wheel . --no-deps -w dist, install the wheel into a fresh environment, run pip check, then run the README tests outside src. Check that the downloaded source archive rebuilds.
2. On Windows use Python 3.13 x64 in an isolated environment with python -m pip install -r packaging/windows.txt and run packaging/build.ps1. Verify the unzipped application in a temporary data directory.
3. Run docker compose config --quiet and docker compose up -d --build with a disposable project and password. Test reading and parent listeners and volume persistence. Never remove a personal volume. Run python packaging/image_inventory.py openstoryreader:1.0.0 before archive validation.
4. Audit pinned Python packages with pip-audit --disable-pip --no-deps -r packaging/windows.txt. Generate a CycloneDX inventory using -f cyclonedx-json -o dist/python-sbom.json. Review native, container and optional components separately.
5. Run python packaging/upstream.py --download to fetch missing pinned sources or omit --download to build from dist/upstream offline. Retain the original archives and verify the hashes. Copy src/openstoryreader/release/source.zip to dist, review archives and run python packaging/check_release.py. Recompute digests after any change. Keep the reviewed artifacts together. Review NOTICE.md, verify rights and corresponding sources, set a private reporting contact and sign release files before public publication. No automated upload is configured.

## 二进制分发前 / Binary preflight

1. 检查 docs/rights.md 的每项证据。用 packaging/verify_voice.py 比对六段合成音频。逐项保留证据后勾选并重建。审核记录不得包含儿童或私人联系信息。
2. 在 SECURITY.md 的 Private contact 行填入经维护者授权的专用邮箱或私密报告 HTTPS 地址。用无特权账号确认可提交、仅维护者可读、收件和回复可用。若以后使用 GitHub，先在仓库设置中启用 [private vulnerability reporting](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability)，再核对实际入口。不要使用公开 Issue 或个人 Git 邮箱替代。
3. Publish source.zip and upstream-source.zip next to each binary with SHA256SUMS, python-sbom.json, notices and rebuild directions. Keep an accessible copy for as long as required. Verify access without privileged credentials. For PyMuPDF use the matching mupdf-1.28.2-source.tar.gz identified in setup.py. Review native build options and upstream notices before distributing. Check Windows DLL redistribution terms and the base image separately. The 14 archives are not a complete Docker OS source mirror.
4. Before releasing a Docker image, inventory the exact installed packages with dpkg-query and preserve /usr/share/doc copyright files. Review the image digest and system source obligations. Prefer shipping the build recipe until that review is complete.

## Windows signing

Use a trusted code-signing certificate in CurrentUser/My with a hardware-backed or provider-managed private key available through the Windows provider. Obtain the SHA-1 thumbprint through a trusted channel. It selects the certificate only. Install the Windows SDK. Never commit PFX, passwords or tokens. Use an approved HTTPS RFC 3161 endpoint. Run from the isolated build environment in PowerShell.

    Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert
    .\packaging\build.ps1 -Thumbprint $thumbprint -TimestampUrl $tsa
    Copy-Item src/openstoryreader/release/source.zip dist/source.zip -Force
    .\packaging\public-check.ps1 -Thumbprint $thumbprint

The build signs the final executable before compression with SHA-256 file and timestamp digests. It verifies Microsoft SignTool, checks exit status and validates Authenticode publisher and timestamp. Third-party DLLs are not re-signed. The public check reopens the actual ZIP and checks its executable. An unsigned local build is supported by omitting both parameters and fails the public check. Confirm the publisher and timestamp on a separate clean Windows machine. Distribute SHA256SUMS over a trusted authenticated channel as the executable signature does not cover the ZIP or adjacent files. See [Microsoft SignTool](https://learn.microsoft.com/en-us/windows/win32/seccrypto/signtool).

## 1.0.0 本地候选交付边界

- Windows 构建隔离 PATH。按 [Microsoft 再分发说明](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files) 避免依赖未知来源的运行库授权。原构建从其他应用搜到 44 个 DLL，另有 Python 自带的两个 VC 运行库。新版从生成目录排除这些文件。缺运行库时由用户按 README 安装官方 x64 版本。核查 native.sha256 的来源和实际文件，保留 CPython、OpenSSL、Tcl/Tk、libffi、Expat、mpdecimal、zlib 及 MuPDF 附属声明。逐项比对原生库构建参数、补丁和源码，核实许可证要求的源码完整性。不得仅凭文件哈希勾选。
- Docker 只交付 Dockerfile 和 Compose。镜像留在本机。docker-notices.zip 按镜像 ID 保存包版本、版权、通用许可、Python 清单及源码索引。若另行分发镜像，先按[Debian 分发说明](https://www.debian.org/CD/vendors/legal)逐版本备齐适用源码、Debian 补丁、构建脚本、基础层及 pip 内嵌组件许可与源码，验证匿名下载与重建。不得把索引当成源码包。
- 只从核准的源码导出发行。对照 docs/rights.md 中适用于本次交付的签核，保留公开包外的复验记录。未通过时只允许本地测试。

## 首次公开导出 / Initial source export

1. 仅允许 packaging/source.txt 所列文件。对照 packaging/assets.sha256 核准 10 个样书文件。检查路径、文本及 PDF 元数据，排除旧版素材、密钥、个人目录、数据库与日志。不要复制 Git 历史或本地验收附件。
2. 正式导出运行 python packaging/prepare.py --public-source。将生成的 src/openstoryreader/release/source.zip 复制到独立交付目录。解压到全新空目录，运行 docker compose config --quiet 并在本地构建 Docker 镜像，对比内嵌源码的文件名和逐文件哈希。
3. 按 docs/acceptance.md 复验，记录测试环境、结果、镜像 ID 与校验值。保留原始导出包，勿将构建工作目录直接作为发布树。
4. 首次公开已从核准源码单独初始化仓库。后续更新保留公开提交历史，不引入开发仓库历史。

## 延后执行的二进制整批复核

- 从干净提交克隆，先运行 prepare.py，再构建 wheel、Windows ZIP 和 Compose 镜像。测试使用独立项目、临时密码与临时卷。
- 执行 python packaging/image_inventory.py openstoryreader:1.0.0，核对 docker-image.txt 与 docker image inspect openstoryreader:1.0.0 --format '{{.Id}}'。将镜像内 release/source.zip 解压并逐文件对照 dist/source.zip。
- python packaging/check_release.py 要求同批次的镜像 ID、软件包表和许可归档。核对 Windows 顶层及内嵌声明、原生清单、wheel、项目和上游源码。对 SHA256SUMS 的 8 个条目独立复算。
- 产物哈希与测试结果放在源码之外，标明构建提交。保留签名、私密反馈与权属检查。未经核准不公开分发。

## Windows 沙盒复验

在已启用 Windows 沙盒的 x64 主机上，从仓库根目录运行以下命令。只使用可信的本地构建。

    .\packaging\sandbox.ps1 -Zip .\dist\OpenStoryReader-1.0.0-win-x64.zip

双击输出的 Reader.wsb。工具在临时目录准备独立副本和校验值，只读映射这三个输入文件，禁用网络和剪贴板。校验值用于检测复制差异，仍需与发布 SHA256SUMS 比对。结束后可删除该次输出的 osr-review 目录。不要映射个人书库。

1. 确认显示 SHA256 verified 并与发布清单核对，按键继续。记录操作系统、ZIP 哈希、PATH 探测和 System32 的三个 DLL 存在状态。若已有运行库文件，不能记为无 VC++ 实测。不要删除系统文件。若程序退出或报告 DLL 错误，记录原文和退出码。需要时在沙盒中运行解压目录的 StartReader.cmd 查看缺失项。
2. 脚本通过 StartReader.cmd 启动。缺少运行库时核对 ReadSamples.html 离线样书，有运行库时核对 EXE 和三本内置样书，启动后检查默认浏览器里的书目。无浏览器时单列阻塞原因。逐本选书。两本有声书分别点击朗读，听清三句并确认按 1、2、3 翻页。第二本手翻第 4 页。第三本确认朗读禁用并手翻 4 页。记录可听声音与页面切换，HTTP 正常不能代替听校。
3. 在关闭沙盒前记录结果。仅此临时实例可写入测试数据。无系统 Python 和 FFmpeg 的阅读验证不覆盖音频导入、OCR 或转写。缺少 VC++ 时须另行安装官方运行库，安装后的通过不能计入零依赖结果。

## 展示资源与社区文件

按 docs/media/README.md 复核样书画面与合成朗读标记，确保截图没有私人路径、档案或凭据。更新图标或演示后复核 packaging/media.sha256。确认 Windows 图标、网页图标、两个 Issue 表单及 PR 模板随相应构建交付。公开前将展示材料一并纳入样书权属审核。正式托管平台的表单呈现和反馈渠道须另行实测。

## 2026-12-16 本地全包审查记录

- [x] 在只含 Git 索引文件的目录构建。核对 Git、source.txt、Docker 上下文三份清单。运行工作流检查及历史敏感信息模式扫描。
- [x] 校验网页目录和包内文件、样书及演示素材。运行六句原音复核、Windows 与 Ubuntu 回归及 Docker 临时卷复验。
- [x] 对照 Windows 锁文件、SBOM、原生文件哈希和上游源码清单。仅供本地验收的包不作正式分发。
- [ ] Windows 二进制恢复分发时完成 [权属记录](rights.md) 中的全部适用签核。
- [ ] 完成签核和文件修改后从最终提交重新构建。将项目源码和对应依赖源码与二进制一同提供，保留许可文件，仅发布 Docker 构建配方。运行 packaging/public-check.ps1，并对签名包在干净 Windows 上复验，重新核对 SHA256SUMS。

Windows 真实对齐基准用 Base.en，Tiny.en 用于模型切换测试。末句测试需保留 0.12 秒容差。模型改变时单列结果，不沿用其他模型的验收结论。

## v1.0.2 · GitHub Pages

[在线体验](https://andsgo.github.io/OpenStoryReader/) 由 gh-pages 分支根目录提供。主分支仅保存构建源文件。不要直接部署仓库或个人书库。

1. 安装 Python 3.11+、FFmpeg（含 libmp3lame）和浏览器。运行 python packaging/prepare.py --public-source、python -m pip install ".[dev]" 和 python -m playwright install chromium。
2. 在仓库根目录运行 python packaging/pages.py build/site，目标必须不存在。脚本读取三本原创书和页面顺序，通过 espeakng-loader 0.2.4 生成专用音轨。从 v1.2.0 起本地版点读也使用此依赖。
3. 检查输出只有 index.html、icon.svg、.nojekyll、11 个 JPEG 和 3 个 MP3。将这 17 个文件同步到独立的 gh-pages 检出目录，检查变更后提交。保留原部署历史。
4. 确认 Pages 部署成功，设置 OSR_DEMO_URL 为上述 HTTPS 网址并运行 python -m unittest discover -s tests -p test_pages.py -v。未设置此变量时测试使用新生成的本地副本。检查双语 README、仓库 Website 和源码链接。
