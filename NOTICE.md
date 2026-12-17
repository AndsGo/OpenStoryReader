# OpenStoryReader 1.3.1 · 资源、许可与对应源码 / Notices and source

## v1.3.1 source and Docker recipes / 源码和构建配方

The source ZIP includes project files, Paper Harbour samples, presentation assets and license notices. Installers fetch dependencies separately. No executable, wheel, third-party source archive or container image accompanies this edition. Instructions below for binary distribution apply only to future binary releases.

本次核对 [Docker 运行清单](packaging/runtime.txt) 与本地镜像中的包元数据。PyMuPDF 1.28.2 采用 [AGPL 选项](https://pymupdf.readthedocs.io/en/latest/about.html)，另核对原生 MuPDF 版本。MarkupSafe 3.0.4、psutil 7.2.2、Werkzeug 3.1.9 标注 BSD-3-Clause。依赖由构建者另行获取。源码安装的版本范围见 pyproject.toml，实际解析版本可能不同。保留项目 [AGPL-3.0-only](LICENSE)、第三方声明和源码入口。对外提供修改后的网络服务时请核对许可第 13 节并提供相应源码。

## Local certificate creation / 家庭证书生成

The optional tls extra and development tests install [cryptography](https://github.com/pyca/cryptography) separately. See its [Apache-2.0 or BSD-3-Clause licensing and bundled component notices](https://github.com/pyca/cryptography/blob/main/LICENSE). The HTTPS listener uses Python ssl. No certificates, keys or cryptography wheels are included in the source archive. Docker needs only the server certificate and key mounted at runtime.

## Local builds and future binary distribution

Windows x64 requires the system [VC++ v14 runtime](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist). Build Docker locally from the recipe. No image is offered for redistribution. Edition 2 reuses demo IDs, so prior demo progress may carry over.

Project code and documentation use AGPL-3.0-only. See /license and /source.zip in prepared builds. Keep the project archive and upstream-source.zip alongside the binaries and make both downloadable without extra charge. In the project source, packaging/upstream.json lists component, version, archive, exact HTTPS URL and SHA-256 for all 14 upstream downloads. Run python packaging/upstream.py --download from the extracted source to obtain and verify them. Offline distributors should supply both ZIPs directly. Preserve continued access for recipients. Do not assume a link to a project homepage is enough.

项目源码包内有构建、发布及样书校验脚本。二进制分发时依赖源码另见同批次的 upstream-source.zip，或按 packaging/upstream.json 的直链和校验值逐项获取。上游包内有其自身测试文件，未作为绘本上架。家庭数据、私人书库、语音引擎及语音模型不随应用分发。

## Paper Harbour

The project records identify Pip Sets Sail, The Night Train and Lantern Steps as original demos intended for the project license. The first two use synthetic speech matching eSpeak NG 1.52.0 built-in en-us. The last is PDF only. No third-party voice packs are required to reproduce the comparison. See docs/rights.md and packaging/assets.sha256. Creation evidence does not independently establish ownership. The project initiator approved the original sample and presentation materials for AGPL-3.0-only distribution on 2026-12-16.

## Runtime and build dependencies

- PyMuPDF and MuPDF 1.28.2 use the AGPL option here. Both source trees are needed. The PyMuPDF source alone does not include the native tree. Preserve MuPDF COPYING, docs/license.md and thirdparty notices. https://pymupdf.readthedocs.io/en/latest/about.html
- Werkzeug 3.1.9, MarkupSafe 3.0.4 and psutil 7.2.2 use BSD-3-Clause.
- CPython 3.13.7 for Windows uses the PSF license and historical terms. Preserve Python.txt, the separate Microsoft CRT conditions and native library notices. SQLite is public domain. OpenSSL 3.0.16 uses Apache-2.0, libffi 3.4.4 uses MIT, Tcl/Tk 8.6.15 use their permissive terms and zlib 1.3.1 uses the zlib license.
- PyInstaller 6.22.3 uses GPL-2.0-or-later with its bootloader exception. Its runtime hooks use Apache-2.0. Community hooks 2026.11 use GPL-2.0-or-later for ordinary hooks and Apache-2.0 for runtime hooks.
- Build tools include altgraph 0.17.5, pefile 2024.8.26 and setuptools 84.2.1 under MIT, packaging 26.4 under Apache-2.0 OR BSD-2-Clause and pywin32-ctypes 0.2.3 under BSD-3-Clause. Versions and full notices are in the Windows licenses folder.
- Docker uses a digest-pinned Python slim image with CPython 3.13.18. Its source hash matches PYTHON_SHA256 in the image. Preserve system package notices. The companion covers the listed application dependencies, not every base image component. Review the exact image separately before distributing an image. External FFmpeg, OCR, Whisper models and optional development tools are not shipped.

This is an inventory, not legal clearance. Review the signed artifact, native binary provenance, source availability and applicable rights before publication.

## Pages build tool

The demo generator uses espeakng-loader 0.2.4 and eSpeak NG 1.52.0 for synthetic English narration. The Python app and Docker build now install this speech engine for offline pronunciation. It is absent from the static Pages site. See [loader source](https://github.com/thewh1teagle/espeakng-loader/tree/0ddc87adf77e5850d7eeb542ac8a87d421b64daa), [engine source](https://github.com/espeak-ng/espeak-ng/tree/4870adfa25b1a32b4361592f1be8a40337c58d6c) and the hashes in packaging/upstream.json. See [sample provenance](docs/rights.md) and the [eSpeak NG license](https://github.com/espeak-ng/espeak-ng#license).

## Optional English models

Base.en and Tiny.en are separate downloads from [whisper.cpp GGML files](https://huggingface.co/ggerganov/whisper.cpp/tree/5359861c739e955e79d9a303bcbc70fb988958b1). The pinned sizes and SHA-256 values are in src/openstoryreader/model_download.py. No weights are bundled. See the [Whisper project](https://github.com/openai/whisper) for model provenance and terms.

## Offline English dictionary / 离线英汉词典

The English word list, inflections and abridged Chinese glosses in english.tsv
derive from [ECDICT](https://github.com/skywind3000/ECDICT/tree/39cfb9672c0906b63569e0453c2e6abfb9ab182a)
under the MIT license below. To reproduce, download ecdict.csv from this revision
(SHA-256 d1ecbdf9ee2b920afb6f430ca6b6bb9f559588cf0dff86e04bd255f9390843cc)
and run `python packaging/dictionary.py ecdict.csv`. The converter selects tagged
or common entries, shortens senses and links inflected forms to headwords.
Sample reading hints are maintained separately in vocabulary.py.

词表、词形与精简中文释义来自上述版本的 ECDICT。释义供参考，未按语境自动消歧。

MIT License

Copyright (c) 2025 Linwei

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
