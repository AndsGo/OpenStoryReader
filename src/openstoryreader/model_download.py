"""Install only the two reviewed English GGML models. No client-supplied URLs."""
import hashlib
from http.client import HTTPException
import importlib.util
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from tempfile import NamedTemporaryFile
from threading import Thread
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile

REVISION = '5359861c739e955e79d9a303bcbc70fb988958b1'
MODELS = {
    'base.en': (147964211, 'a03779c86df3323075f5e796cb2ce5029f00ec8869eee3fdfb897afe36c6d002'),
    'tiny.en': (77704715, '921e4cf8686fdd993dcd081a5da5b6c365bfde1162e72b08d75ac75289920b1f'),
}
TESSDATA_REV = '923915d4ced2a7235221788285785a29c4a42d4a'
TESSDATA_ENG = (4113088, '7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2')
WHISPER_CLI_TAG = 'b4938'
WHISPER_CLI_WIN_X64 = (
    8361840,
    'c2a4b60edb11f7e11a9191ffb50929535527d4d91c9903dbe3e554583bbbc63d',
    f'https://github.com/ggml-org/whisper.cpp/releases/download/{WHISPER_CLI_TAG}/whisper-bin-x64.zip',
)
KOKORO_TAG = 'model-files-v1.0'
KOKORO_FILES = (
    (
        'kokoro-v1.0.int8.onnx',
        92361271,
        '6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb',
        f'https://github.com/thewh1teagle/kokoro-onnx/releases/download/{KOKORO_TAG}/kokoro-v1.0.int8.onnx',
    ),
    (
        'voices-v1.0.bin',
        28214398,
        'bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d',
        f'https://github.com/thewh1teagle/kokoro-onnx/releases/download/{KOKORO_TAG}/voices-v1.0.bin',
    ),
)
CTC_FILES = (
    (
        'model_int8.onnx',
        95212776,
        '2aa77535eea4282df0374ff011c330e7abd84010f5d0cc079e5ed6c8ede2b6c5',
        'https://huggingface.co/onnx-community/wav2vec2-base-960h-ONNX/resolve/main/onnx/model_int8.onnx',
    ),
    (
        'vocab.json',
        358,
        '4178db26b3c7570f6a47f14ac6a1c7b32950b8c2800fb097287e53776934f1c5',
        'https://huggingface.co/onnx-community/wav2vec2-base-960h-ONNX/resolve/main/vocab.json',
    ),
)


def _spec(name, filename):
    if name == 'tessdata-eng':
        return (*TESSDATA_ENG, f'https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/{TESSDATA_REV}/{filename}')
    if name == 'whisper-cli':
        return WHISPER_CLI_WIN_X64
    size, expected = MODELS[name]
    return size, expected, f'https://huggingface.co/ggerganov/whisper.cpp/resolve/{REVISION}/{filename}'


def _extract_whisper_cli(archive_path, dest_dir):
    allowed = {'whisper-cli.exe', 'whisper.dll', 'ggml.dll', 'ggml-base.dll'}
    with ZipFile(archive_path) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            base = Path(info.filename).name
            if base not in allowed and not (base.startswith('ggml-cpu-') and base.endswith('.dll')):
                continue
            if info.file_size > 20 * 1024 * 1024:
                raise ValueError('压缩包内文件过大。')
            out = dest_dir / base
            with zf.open(info) as src, NamedTemporaryFile(dir=dest_dir, delete=False) as tmp:
                shutil.copyfileobj(src, tmp)
                tmp_path = Path(tmp.name)
            try:
                tmp_path.replace(out)
            finally:
                tmp_path.unlink(missing_ok=True)


def _download_one(target, size, expected, url, job):
    if target.is_symlink():
        raise ValueError('模型路径不能是链接。')
    if target.exists():
        with target.open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
                raise ValueError('同名文件校验不符，已保留原文件。请先移走该文件再试。')
        job['received'] += size
        return
    if shutil.disk_usage(target.parent).free < size:
        raise ValueError('磁盘空间不足。')
    temp = None
    try:
        digest = hashlib.sha256()
        with urlopen(url, timeout=30) as response, NamedTemporaryFile(dir=target.parent, delete=False) as output:
            temp = Path(output.name)
            written = 0
            while chunk := response.read(256 * 1024):
                if written + len(chunk) > size:
                    raise ValueError('文件超出预期大小，已停止下载。')
                output.write(chunk)
                digest.update(chunk)
                written += len(chunk)
                job['received'] += len(chunk)
        if written != size or digest.hexdigest() != expected:
            raise ValueError('文件不完整或 SHA-256 校验失败，请重试。')
        os.link(temp, target)
    finally:
        if temp:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass


def install(target, job):
    if job['name'] == 'kokoro-tts':
        try:
            for fname, size, expected, url in KOKORO_FILES:
                _download_one(target / fname, size, expected, url, job)
            if importlib.util.find_spec('kokoro_onnx') is None:
                if getattr(sys, 'frozen', False):
                    raise ValueError('当前便携版未内置 kokoro-onnx，请升级到最新安装包。')
                proc = subprocess.run(
                    [sys.executable, '-m', 'pip', 'install', 'kokoro-onnx>=0.4.9'],
                    capture_output=True, text=True, timeout=300,
                )
                if proc.returncode != 0 or importlib.util.find_spec('kokoro_onnx') is None:
                    raise ValueError('模型已下载，但自动安装 kokoro-onnx 失败，请手动执行 pip install kokoro-onnx。')
        except ValueError as exc:
            job['error'] = str(exc)
        except (OSError, HTTPException, subprocess.SubprocessError):
            job['error'] = '下载或安装失败，请检查网络、磁盘和目录权限，也可手动安装。'
        finally:
            job['running'] = False
        return
    if job['name'] == 'ctc-align':
        try:
            for fname, size, expected, url in CTC_FILES:
                _download_one(target / fname, size, expected, url, job)
            if importlib.util.find_spec('onnxruntime') is None or importlib.util.find_spec('numpy') is None:
                if getattr(sys, 'frozen', False):
                    raise ValueError('当前便携版未内置 onnxruntime，请升级到最新安装包。')
                proc = subprocess.run(
                    [sys.executable, '-m', 'pip', 'install', 'onnxruntime>=1.19', 'numpy>=1.26'],
                    capture_output=True, text=True, timeout=300,
                )
                if proc.returncode != 0 or importlib.util.find_spec('onnxruntime') is None:
                    raise ValueError('模型已下载，但自动安装 onnxruntime 失败，请手动执行 pip install onnxruntime numpy。')
        except ValueError as exc:
            job['error'] = str(exc)
        except (OSError, HTTPException, subprocess.SubprocessError):
            job['error'] = '下载或安装失败，请检查网络、磁盘和目录权限，也可手动安装。'
        finally:
            job['running'] = False
        return
    size, expected, url = _spec(job['name'], target.name)
    temp = None
    try:
        if target.is_symlink():
            raise ValueError('模型路径不能是链接。')
        if target.exists():
            if job['name'] == 'whisper-cli':
                job['received'] = size
                return
            with target.open('rb') as stream:
                if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
                    raise ValueError('同名文件校验不符，已保留原文件。请先移走该文件再试。')
            job['received'] = size
            return
        if shutil.disk_usage(target.parent).free < size:
            raise ValueError('磁盘空间不足。')
        digest = hashlib.sha256()
        with urlopen(url, timeout=30) as response, NamedTemporaryFile(dir=target.parent, delete=False) as output:
            temp = Path(output.name)
            while chunk := response.read(256 * 1024):
                if job['received'] + len(chunk) > size:
                    raise ValueError('文件超出预期大小，已停止下载。')
                output.write(chunk)
                digest.update(chunk)
                job['received'] += len(chunk)
        if job['received'] != size or digest.hexdigest() != expected:
            raise ValueError('文件不完整或 SHA-256 校验失败，请重试。')
        if job['name'] == 'whisper-cli':
            _extract_whisper_cli(temp, target.parent)
            if not target.is_file():
                raise ValueError('压缩包内未找到 whisper-cli.exe。')
        else:
            # Atomic publication without replacing a concurrently created model.
            os.link(temp, target)
        if (job['name'] in MODELS and not getattr(sys, 'frozen', False)
                and importlib.util.find_spec('pywhispercpp') is None):
            from .tools.narration import _ffmpeg_has_whisper, whisper_cli
            if not whisper_cli() and not _ffmpeg_has_whisper():
                subprocess.run([sys.executable, '-m', 'pip', 'install', 'pywhispercpp>=1.2'],
                               capture_output=True, text=True, timeout=300)
    except (ValueError, BadZipFile) as exc:
        job['error'] = str(exc)
    except (OSError, HTTPException):
        job['error'] = '下载或安装失败，请检查网络、磁盘和目录权限，也可手动安装。'
    finally:
        if temp:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                job['error'] = '无法清理临时文件，请检查模型目录权限。'
        job['running'] = False


def download(server, home, action, form):
    # Called under the local management lock. Transfer runs outside it.
    job = getattr(server, 'download', {})
    if action == 'model-status':
        return job.copy()
    name = form.get('name')
    if name not in ('tessdata-eng', 'whisper-cli', 'kokoro-tts', 'ctc-align') and name not in MODELS:
        raise ValueError('请选择支持的英文模型。')
    if name == 'whisper-cli' and not (sys.platform == 'win32' and platform.machine().lower() in ('amd64', 'x86_64')):
        raise ValueError('仅 Windows x64 支持一键下载 Whisper 引擎，请手动安装 whisper-cli。')
    if job.get('running'):
        raise ValueError('已有模型正在下载。')
    if name == 'tessdata-eng':
        kind, sub, filename, total = 'ocr', 'tessdata', 'eng.traineddata', TESSDATA_ENG[0]
    elif name == 'whisper-cli':
        kind, sub, filename, total = 'cli', 'bin', 'whisper-cli.exe', WHISPER_CLI_WIN_X64[0]
    elif name == 'kokoro-tts':
        kind, sub, filename, total = 'tts', 'tts', '', sum(f[1] for f in KOKORO_FILES)
    elif name == 'ctc-align':
        kind, sub, filename, total = 'align', 'align', '', sum(f[1] for f in CTC_FILES)
    else:
        kind, sub, filename, total = 'model', 'models', f'ggml-{name}.bin', MODELS[name][0]
    folder = home / sub
    folder.mkdir(parents=True, exist_ok=True)
    if folder.is_symlink() or folder.resolve().parent != home.resolve():
        raise ValueError('模型目录不能指向其他位置。')
    target = folder / filename if filename else folder
    job = dict(name=name, kind=kind, file=target.name, running=True, received=0, total=total)
    server.download = job
    Thread(target=install, args=(target, job), daemon=True).start()
    return job.copy()
