"""Local library selection, spread detection and atomic metadata updates."""
from collections import Counter
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

import pymupdf as fitz

from .book_packages import LAYOUTS, _media_hash, discover_packages, file_hash, read_package
from .reading_pages import _render_lock, halves_for_layout
from .tools.narration_text import words
from .tools.import_book import probe_audio
from .tools.pack import import_archive
from .studio import batch_align, studio
from .environment import environment


def native_picker():
    import tkinter as tk
    from tkinter.filedialog import askdirectory
    root = tk.Tk()
    root.withdraw()
    sys.stdout.buffer.write(askdirectory(parent=root, mustexist=True).encode('utf-8'))


def choose_folder():
    # Tk must run on a main thread.
    args = ['--pick-folder'] if getattr(sys, 'frozen', False) else [
        '-c', 'from openstoryreader.manage import native_picker; native_picker()']
    result = subprocess.run([sys.executable, *args], capture_output=True)
    if result.returncode:
        raise ValueError('无法启动系统选择器，请输入本机完整路径。')
    return result.stdout.decode('utf-8')


def write_json(path, data):
    with TemporaryDirectory(dir=path.parent) as tmp:
        staged = Path(tmp) / path.name
        staged.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        staged.replace(path)


def select_library(server, location):
    root = Path(location).expanduser()
    if not location or not root.is_absolute() or not root.is_dir():
        raise ValueError('请选择已存在的书库根目录或空文件夹。')
    root = root.resolve()
    shelf = root / 'books'
    if not shelf.is_dir() and any(root.iterdir()):
        raise ValueError('请选择包含 books 的上级目录，或空文件夹。')
    if shelf.resolve().parent != root:
        raise ValueError('books 不能指向书库外部。')
    shelf.mkdir(exist_ok=True)
    with _render_lock:
        books = {b['id']: b for b in discover_packages(root)}
    if getattr(server, 'share_server', None):
        from .http import stop_share
        stop_share(server)
    server.config.parent.mkdir(parents=True, exist_ok=True)
    write_json(server.config, str(root))
    server.root, server.books = root, books
    server.generation = uuid4().hex
    server.setup = False


def detect(page):
    # A pale central gutter with visible content on both sides suggests a spread.
    rect = page.rect
    ratio = rect.width / rect.height
    if .9 < ratio < 1.15:
        return 'single'
    pix = page.get_pixmap(matrix=fitz.Matrix(180 / rect.width, 180 / rect.height),
                          colorspace=fitz.csGRAY, alpha=False)
    data = pix.samples
    horizontal = ratio >= 1.15
    def ink(i):
        line = data[i::pix.width] if horizontal else data[i*pix.width:(i+1)*pix.width]
        return sum(v < 247 for v in line) / len(line)
    if max(ink(i) for i in range(89, 91)) > .025:
        return 'single'
    for start in (12, 102):
        if max(ink(i) for i in range(start, start + 66, 3)) < .04:
            return 'single'
    # Narrow print gutters are stronger evidence than open space in a drawing.
    if not (1.24 <= ratio <= 1.34 or .74 <= ratio <= .80):
        if min(max(ink(i) for i in region) for region in (range(80, 89), range(91, 100))) < .08:
            return 'single'
    return 'horizontal' if horizontal else 'vertical'


def inspect_pdf(path, scans=None):
    with _render_lock, fitz.open(path) as doc:
        if not doc.is_pdf or doc.needs_pass or not len(doc):
            raise ValueError('需要未加密的有效 PDF。')
        layouts = []
        for page in doc:
            layout = detect(page)
            layouts.append(layout)
            if scans is not None:
                for clip in halves_for_layout(page.rect, layout) or (page.rect,):
                    if not words(page.get_text(clip=clip)):
                        scans.append(page.number)
        return layouts


def metadata(form):
    fields = {k: form.get(k, '').strip() for k in ('title', 'series', 'level')}
    if not fields['title'] or not fields['series'] or any(len(v) > 160 for v in fields.values()):
        raise ValueError('请填写书名和系列，每项最多 160 字。')
    return {k: v for k, v in fields.items() if v}


def manage(server, action, form, files):
    if form.get('generation') != server.generation:
        raise ValueError('书库已切换，请刷新网页。')
    if action in ('environment', 'preferences', 'benchmark', 'model-install', 'model-status'):
        return environment(server, action, form)
    if action == 'choose':
        return dict(path=choose_folder())
    if action == 'select':
        select_library(server, form.get('path', '').strip())
        return {}
    if server.root == server.demo:
        raise ValueError('示例书库只读，请先选择自己的书库。')
    shelf = server.root / 'books'
    if shelf.resolve().parent != server.root:
        raise ValueError('书库路径已改变，请重新选择。')
    if action in ('batch-align', 'batch-align-status', 'batch-align-stop'):
        return batch_align(server, action, form)
    if action in ('review', 'manual', 'align', 'save-review', 'publish', 'discard'):
        return studio(server, action, form)
    if action == 'delete':
        if server.job.get('running'):
            raise ValueError('正在对齐绘本，请稍后再删除。')
        book = server.books.get(form.get('id'))
        if not book:
            raise ValueError('未找到绘本。')
        folder = book['folder']
        if folder.is_symlink() or folder.resolve().parent != shelf.resolve():
            raise ValueError('书目路径已改变，请重新选择书库。')
        manifest = folder / 'book.json'
        if not manifest.is_file() or form.get('revision') != file_hash(manifest):
            raise ValueError('书目已更新，请刷新后重试。')
        shutil.rmtree(folder)
        server.books.pop(book['id'], None)
        draft = server.root / 'reports' / (book['id'] + '-studio.json')
        if draft.is_file() and not draft.is_symlink():
            draft.unlink(missing_ok=True)
        return dict(deleted=book['id'])
    if action == 'batch-delete':
        if server.job.get('running'):
            raise ValueError('正在对齐绘本，请稍后再删除。')
        ids = json.loads(form.get('ids', '[]'))
        if not isinstance(ids, list) or not ids:
            raise ValueError('请先选择要删除的绘本。')
        deleted, failed = [], []
        for bid in ids:
            book = server.books.get(bid)
            if not book:
                continue
            folder = book['folder']
            if folder.is_symlink() or folder.resolve().parent != shelf.resolve():
                failed.append(f"{book['title']}：书目路径异常")
                continue
            shutil.rmtree(folder)
            server.books.pop(bid, None)
            draft = server.root / 'reports' / (bid + '-studio.json')
            if draft.is_file() and not draft.is_symlink():
                draft.unlink(missing_ok=True)
            deleted.append(bid)
        return dict(deleted=deleted, failed=failed)
    if action == 'batch-edit':
        ids = json.loads(form.get('ids', '[]'))
        if not isinstance(ids, list) or not ids:
            raise ValueError('请先选择要调整的绘本。')
        series = (form.get('series') or '').strip()
        level = (form.get('level') or '').strip()
        clear_level = form.get('clearLevel') == 'yes'
        if not series and not level and not clear_level:
            raise ValueError('请填写要修改的系列或级别。')
        if len(series) > 80 or len(level) > 40:
            raise ValueError('系列或级别名称过长。')
        updated, failed = [], []
        for bid in ids:
            book = server.books.get(bid)
            if not book:
                continue
            path = book['folder'] / 'book.json'
            if path.resolve() != path or not path.is_file():
                failed.append(f"{book['title']}：书目路径异常")
                continue
            original = json.loads(path.read_text(encoding='utf-8-sig'))
            if series:
                original['series'] = series
            if clear_level:
                original.pop('level', None)
            elif level:
                original['level'] = level
            write_json(path, original)
            new_series = original.get('series', book['series'])
            new_level = original.get('level', new_series)
            server.books[bid] = book | dict(
                series=new_series, level=new_level, levelSet='level' in original,
                _manifest=original, revision=file_hash(path))
            updated.append(bid)
        return dict(updated=updated, failed=failed)
    if action == 'edit':
        book = server.books.get(form.get('id'))
        if not book:
            raise ValueError('未找到绘本。')
        path = book['folder'] / 'book.json'
        if path.resolve() != path or not path.is_file():
            raise ValueError('书目路径已改变，请重新选择书库。')
        original = json.loads(path.read_text(encoding='utf-8-sig'))
        if original != book['_manifest']:
            raise ValueError('文件已在外部修改，请重启后重试。')
        if form.get('revision') != file_hash(path):
            raise ValueError('书目已更新，请刷新后重试。')
        fields = metadata(form)
        original.pop('level', None)
        original.update(fields)
        write_json(path, original)
        server.books[book['id']] = book | fields | dict(
            level=fields.get('level', fields['series']), _manifest=original, revision=file_hash(path))
        return dict(id=book['id'])
    if action == 'import-pack':
        if 'pack' not in files:
            raise ValueError('请选择 .osr.zip 或 .osr-cues.zip 绘本包。')
        with TemporaryDirectory(prefix='.packup-', dir=shelf) as tmp:
            archive = Path(tmp) / 'upload.zip'
            files['pack'].save(archive)
            return import_archive(archive, server.root, server_books=server.books)
    if action not in ('inspect', 'import') or 'pdf' not in files:
        raise ValueError('请选择一本 PDF。')
    with TemporaryDirectory(prefix='.upload-', dir=shelf) as tmp:
        folder = Path(tmp)
        pdf = folder / 'book.pdf'
        files['pdf'].save(pdf)
        with pdf.open('rb') as stream:
            if b'%PDF-' not in stream.read(1024):
                raise ValueError('文件内容不是 PDF。')
        digest = file_hash(pdf)
        for book in server.books.values():
            if digest == _media_hash(book['folder'] / 'book.pdf'):
                raise ValueError(f"PDF 已存在 · {book['id']} {book['title']}")
        scans = []
        layouts = inspect_pdf(pdf, scans if action == 'inspect' else None)
        if action == 'inspect':
            return dict(counts=Counter(layouts), ocrPages=len(scans))
        fields = metadata(form)
        same = [b for b in server.books.values() if all(
            b[k].strip().casefold() == fields[k].casefold() for k in ('title', 'series'))]
        if same and form.get('allowTitle') != 'yes':
            return dict(conflict=same[0]['id'])
        layout = form.get('layout', 'auto')
        if layout == 'auto':
            layout = Counter(layouts).most_common(1)[0][0]
            fields['pageLayouts'] = {str(i): v for i, v in enumerate(layouts, 1) if v != layout}
        if layout not in LAYOUTS:
            raise ValueError('未知版式。')
        if 'audio' in files:
            audio = folder / 'narration.mp3'
            files['audio'].save(audio)
            fields.update(audioDurationSeconds=probe_audio(audio), audioSource=form.get('audioSource'))
        key = 'LOCAL-' + str(uuid4().int)[:12]
        fields.update(id=key, pdf='book.pdf', layout=layout, source='Local import',
                      edition='1', language=form.get('language', 'en'))
        write_json(folder / 'book.json', fields)
        with _render_lock:
            book = read_package(folder)
        target = shelf / key
        if target.exists():
            raise ValueError('编号冲突，请重新导入。')
        folder.rename(target)
        server.books[key] = book | dict(folder=target)
        return dict(id=key)
