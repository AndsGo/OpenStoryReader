<p align="center"><img src="docs/media/logo.png" width="104" alt="OpenStoryReader"></p>
<h1 align="center">OpenStoryReader</h1>
<p align="center">读自己的绘本，让书页跟着朗读翻动。</p>
<p align="center"><a href="README.md">English</a> · <a href="docs/guide.zh-CN.md">使用指南</a> · <a href="docs/v1.0.0.zh-CN.md">v1.0.0 发布说明</a> · <a href="ROADMAP.md">路线图</a></p>

在自己的电脑或家庭局域网打开 PDF，配上 MP3，标记每一页的开口时间。孩子可以一边听一边看，每次只显示一页。界面为中文，无需注册云端账号。

**[v1.0.0](https://github.com/AndsGo/OpenStoryReader/releases/tag/v1.0.0)** 提供源码和 Docker 构建配方，请在本地构建。暂不提供 Windows 包或容器镜像。

![从最近阅读选择夜班火车，自动翻两页后手动查看结尾](docs/media/demo.gif)

*动图来自真实操作，已压缩等待时间，不含声音。火车在第 3 页到家。第 4 页的「Good night!」没有朗读，可以手动翻看。*

## 先听一本样书

使用 Python 3.11 或更高版本。激活新的虚拟环境后，在项目根目录运行以下命令。

~~~sh
python packaging/prepare.py
python -m pip install .
python -m openstoryreader --root src/openstoryreader/examples
~~~

打开[本地阅读器](http://127.0.0.1:8766)，选择 **Paper Harbour · 2 → The Night Train → 开始听读**。看看画面是否从红色火车切换到绿灯。朗读结束后点击「下一页」查看结尾。按 Ctrl+C 停止服务。

| 使用场景 | 操作方法 |
| --- | --- |
| Windows x64 (local build only / 仅本地构建) | 完整解压 ZIP，双击 StartReader.cmd。缺少 VC++ v14 x64 运行库时仅打开三本离线样书，不保存进度。 |
| 家庭服务器 | 按[使用指南](docs/guide.zh-CN.md)在本地构建 Docker Compose 服务。书库只读，家长入口默认仅宿主机可访问。 |
| 导入自己的书 | 去掉 `--root src/openstoryreader/examples` 重新启动。选择空文件夹，设置家长 PIN，导入 PDF。导入 MP3 需要 ffprobe。 |

## 孩子如何阅读

| 接着上次读 | 跟着朗读翻页 |
| --- | --- |
| ![最近阅读中的三本样书和各自进度](docs/media/shelf.png) | ![火车绘本第 2 页及朗读控制区](docs/media/reading.png) |
| 每个孩子都有独立档案，分别保存收藏和阅读进度。 | 上下拼版和左右拼版都可以拆开读，还能单页重复和调整语速。 |

### 家长如何制作有声绘本

将配套的 PDF 和 MP3 导入可写书库，打开「智能对齐」。可以手动标记时间，也可以配置 [OCR 和转写](docs/guide.zh-CN.md#处理环境)生成候选时间。逐页试听首句，标记未朗读页，最后发布已确认的时间点。图中正在复核第 2 页重复问句的起点 2.44 秒。

![夜班火车第 2 页的手动时间点复核界面](docs/media/review.png)

设备审批、阅读计划、备份和升级步骤见[使用指南](docs/guide.zh-CN.md)。升级前请停服并备份两个数据库。

## 参与项目

[贡献指南](CONTRIBUTING.md) · [行为准则](CODE_OF_CONDUCT.md) · [验收记录](docs/acceptance.md) · [更新日志](CHANGELOG.md)

公开问题与建议可使用 [Issue 模板](.github/ISSUE_TEMPLATE)。请勿公开漏洞细节或家庭数据，详见[安全反馈](SECURITY.md)和[隐私说明](PRIVACY.md)。

项目代码采用 [AGPL-3.0-only](LICENSE)。再分发前请查看[样书权属](docs/rights.md)及[第三方声明](NOTICE.md)。仅导入有权使用的绘本和音频。
