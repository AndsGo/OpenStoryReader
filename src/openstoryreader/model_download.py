"""Install only the two reviewed English GGML models. No client-supplied URLs."""
import hashlib
from http.client import HTTPException
import os
from pathlib import Path
import shutil
from tempfile import NamedTemporaryFile
from threading import Thread
from urllib.request import urlopen

REVISION = '5359861c739e955e79d9a303bcbc70fb988958b1'
MODELS = {
    'base.en': (147964211, 'a03779c86df3323075f5e796cb2ce5029f00ec8869eee3fdfb897afe36c6d002'),
    'tiny.en': (77704715, '921e4cf8686fdd993dcd081a5da5b6c365bfde1162e72b08d75ac75289920b1f'),
}


def install(target, job):
    size, expected = MODELS[job['name']]
    temp = None
    try:
        if target.is_symlink():
            raise ValueError('模型路径不能是链接。')
        if target.exists():
            with target.open('rb') as stream:
                if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
                    raise ValueError('同名文件校验不符，已保留原文件。请先移走该文件再试。')
            job['received'] = size
            return
        if shutil.disk_usage(target.parent).free < size:
            raise ValueError('磁盘空间不足。')
        url = f'https://huggingface.co/ggerganov/whisper.cpp/resolve/{REVISION}/{target.name}'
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
        # Atomic publication without replacing a concurrently created model.
        os.link(temp, target)
    except ValueError as exc:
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
    if name not in MODELS:
        raise ValueError('请选择支持的英文模型。')
    if job.get('running'):
        raise ValueError('已有模型正在下载。')
    folder = home / 'models'
    folder.mkdir(parents=True, exist_ok=True)
    if folder.is_symlink() or folder.resolve().parent != home.resolve():
        raise ValueError('模型目录不能指向其他位置。')
    target = folder / f'ggml-{name}.bin'
    job = dict(name=name, file=target.name, running=True, received=0, total=MODELS[name][0])
    server.download = job
    Thread(target=install, args=(target, job), daemon=True).start()
    return job.copy()
