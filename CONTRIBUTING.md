# Contributing · 贡献指南

Read the [code of conduct](CODE_OF_CONDUCT.md) and [roadmap](ROADMAP.md). Bugs, accessibility reports, documentation fixes and translations are welcome. For a public bug use the [form](.github/ISSUE_TEMPLATE/bug.yml) and reproduce it with a bundled demo. For larger ideas [describe the need](.github/ISSUE_TEMPLATE/feature.yml) before implementation. Report vulnerabilities only as described in [SECURITY.md](SECURITY.md).

欢迎提交问题、无障碍反馈、文档修正和翻译。请先阅读[行为准则](CODE_OF_CONDUCT.md)及[路线图](ROADMAP.md)。用内置样书复现问题，注明操作系统、浏览器、安装方式、页码及时间。较大功能先讨论具体需求。安全漏洞请遵循[私密反馈说明](SECURITY.md)。

## Local checks · 本地验证

Use a fresh Python 3.11+ environment and FFmpeg with ffprobe. 在新的虚拟环境内安装依赖，从仓库根目录执行以下命令。

~~~sh
python packaging/prepare.py
python -m pip install ".[dev]"
python -m pip check
python -m playwright install chromium
python -m unittest discover -s tests -v
~~~

Linux runners may need Chromium system dependencies. See [CI](.github/workflows/test.yml). Report optional OCR, model and GPU skips separately. Use a temporary library. Never attach personal books, voice recordings, family databases, tokens, absolute paths or raw logs.

Linux 系统依赖见[工作流](.github/workflows/test.yml)。请单列模型、OCR 和 GPU 的跳过项。使用临时书库，勿提交私人绘本、录音、家庭数据库、凭据、绝对路径或原始日志。

## Pull requests · 提交变更

Keep one purpose per PR. Include a regression test for fixes and explain migrations and rollback. Update both language guides. Add new public files to packaging/source.txt and .dockerignore together. Check the exported archive and review media provenance before updating a hash. Contributions must be compatible with AGPL-3.0-only. Identify third-party sources and licenses. See [release checks](docs/release.md).

每个 PR 聚焦一个目的。修复请补回归测试，数据变化需写明迁移和回退方法。同步维护双语文档、源码清单和 Docker 白名单。更新哈希前先核实资源来源，复查导出包。贡献需兼容 AGPL-3.0-only，列明第三方来源及许可。
