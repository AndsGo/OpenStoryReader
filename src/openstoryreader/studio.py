"""Per-book review drafts and guarded publication for the local web reader."""
import json
import math
from threading import Thread
from uuid import uuid4

from .book_packages import file_hash, read_package
from .reading_pages import _render_lock
from .tools.ctc_align import ctc_available
from .tools.narration import checked_cues, generate, write_json


def fingerprint(book):
    folder = book['folder']
    timing = folder / 'page-cues.json'
    return dict(pdfSha256=file_hash(folder / 'book.pdf'),
                audioSha256=file_hash(folder / 'narration.mp3'),
                timingHash=file_hash(timing) if timing.exists() else None,
                layout=book['layout'], pageLayouts=book.get('pageLayouts', {}))


def check_files(book):
    folder = book['folder']
    for name in ('book.pdf', 'narration.mp3', 'book.json', 'page-cues.json'):
        path = folder / name
        if path.resolve() != path:
            raise ValueError('文件路径已变更，请重启服务。')
    if file_hash(folder / 'book.json') != book['revision']:
        raise ValueError('绘本已变更，请重启后重新检查。')


def run_job(server, book, draft, model, job, ocr, device):
    try:
        before = fingerprint(book)
        rows = generate(book, book['folder'] / 'narration.mp3', model,
                        lambda message: job.update(message=message), ocr=ocr, device=device)
        with server.lock:
            check_files(book)
            if before != fingerprint(book) or draft.exists():
                raise ValueError('文件在处理期间发生变化，请重新打开。')
            draft.parent.mkdir(parents=True, exist_ok=True)
            write_json(draft, dict(bookId=book['id'], pages=rows, **before))
    except ImportError:
        job['error'] = '缺少 Windows 英文 OCR 组件，请安装 ocr 可选依赖或手动标记。'
    except FileNotFoundError:
        job['error'] = '请检查 FFmpeg、模型和书库文件是否可用。'
    except Exception as exc:
        job['error'] = str(exc)
    finally:
        job['running'] = False


def studio(server, action, form):
    book = server.books.get(form.get('id'))
    if not book or not book['audio']:
        raise ValueError('请选择带 MP3 的绘本。')
    check_files(book)
    folder = book['folder']
    reports = server.root / 'reports'
    if reports.resolve() != reports:
        raise ValueError('报告目录不能指向其他位置。')
    draft = reports / (book['id'] + '-studio.json')
    if draft.is_symlink():
        raise ValueError('草稿不能是链接。')
    job = server.job
    if job.get('running') and job['path'] == draft:
        return dict(running=True, message=job['message'])
    timing = folder / 'page-cues.json'
    if not draft.exists():
        if action == 'align':
            if job.get('running'):
                raise ValueError('有其他绘本正在对齐，请稍后再试。')
            server.job = dict(path=draft, running=True, message='检查音频与绘本')
            Thread(target=run_job, args=(server, book, draft, server.model, server.job, server.ocr, server.device),
                   daemon=True).start()
            return dict(running=True, message='正在开始对齐')
        if action != 'manual':
            if action != 'review':
                raise ValueError('草稿已变更，请重新打开。')
            return dict(ready=False, message=job.get('error') if job.get('path') == draft else '',
                        published=timing.exists(), model=server.model.is_file() or ctc_available())
        with _render_lock:
            current = read_package(folder)
        rows = [dict(route=r, candidateSeconds=t, status='confirmed' if t is not None else 'pending',
                     seconds=t) for r, t in current['readingPages']]
        reports.mkdir(parents=True, exist_ok=True)
        write_json(draft, dict(bookId=book['id'], pages=rows, **fingerprint(book)))
    data = json.loads(draft.read_text(encoding='utf-8'))
    rows = data['pages']
    if [r['route'] for r in rows] != [r for r, _ in book['readingPages']]:
        raise ValueError('草稿页序与当前绘本不符。')
    if action in ('save-review', 'publish', 'discard'):
        if form.get('version') != file_hash(draft):
            raise ValueError('草稿已更新，请关闭后重新打开。')
        if action == 'discard':
            draft.unlink()
            return dict(ready=False, published=timing.exists(), model=server.model.is_file() or ctc_available())
        edits = json.loads(form['edits'])
        if not isinstance(edits, list) or len(edits) != len(rows):
            raise ValueError('复核页数不符。')
        for row, edit in zip(rows, edits):
            if not isinstance(edit, dict) or edit.get('route') != row['route']:
                raise ValueError('复核页序不符。')
            status, seconds = edit.get('status'), edit.get('seconds')
            if status not in ('pending', 'confirmed', 'unread', 'unresolved'):
                raise ValueError('未知复核状态。')
            if seconds is not None and (type(seconds) not in (float, int)
                                        or not math.isfinite(seconds) or seconds < 0):
                raise ValueError('请输入有效秒数。')
            row.update(status=status, seconds=seconds)
        if action == 'publish':
            cues = checked_cues(rows, folder / 'narration.mp3')
            if any(data[k] != v for k, v in fingerprint(book).items()):
                raise ValueError('媒体、书目或已发布的时间表发生变化，不能覆盖。请重新生成草稿。')
            if timing.exists():
                backup = reports / (book['id'] + '-backup-' + uuid4().hex + '.json')
                backup.write_bytes(timing.read_bytes())
            ends = {r['route']: r['endSeconds'] for r in rows
                    if r.get('endSeconds') and r['status'] == 'confirmed' and r['seconds'] == r.get('candidateSeconds')
                    and r['endSeconds'] > r['seconds']}
            verified = ([r['route'] for r in rows
                         if r['status'] == 'confirmed'
                         and (r.get('verified') or r['seconds'] != r.get('candidateSeconds'))]
                        if any('verified' in r for r in rows) else None)
            payload = dict(pdfSha256=data['pdfSha256'], audioSha256=data['audioSha256'], cues=cues)
            if ends:
                payload['ends'] = ends
            if verified is not None:
                payload['verified'] = verified
            write_json(timing, payload)
            server.books[book['id']] = book | dict(readingPages=[[r['route'], cues.get(r['route'])] for r in rows],
                                                   pageEnds=ends, pageVerified=verified)
            data['timingHash'] = file_hash(timing)
        write_json(draft, data)
    return dict(ready=True, pages=rows, version=file_hash(draft), published=timing.exists())


def _run_batch_align(server, books, job):
    reports = server.root / 'reports'
    try:
        for book in books:
            if job.get('stopRequested'):
                job['message'] = '已停止后续对齐。'
                break
            job['current'] = book['title']
            job['message'] = f"正在对齐 {job['done'] + 1} / {job['total']} · {book['title']}"
            draft = reports / (book['id'] + '-studio.json')
            overwrite = bool(job.get('overwrite'))
            try:
                if not overwrite and ((book['folder'] / 'page-cues.json').exists() or draft.exists()):
                    job['skipped'].append(book['id'])
                else:
                    if overwrite and draft.exists() and not draft.is_symlink():
                        draft.unlink(missing_ok=True)
                    before = fingerprint(book)
                    rows = generate(
                        book, book['folder'] / 'narration.mp3', server.model,
                        lambda m: job.update(message=f"{job['done'] + 1}/{job['total']} · {book['title']} · {m}"),
                        ocr=server.ocr, device=server.device,
                    )
                    with server.lock:
                        check_files(book)
                        if before != fingerprint(book) or draft.exists():
                            raise ValueError('文件在处理期间发生变化。')
                        reports.mkdir(parents=True, exist_ok=True)
                        write_json(draft, dict(bookId=book['id'], pages=rows, **before))
                    job['ok'].append(book['id'])
            except Exception as exc:
                job['failed'].append(f"{book['title']}：{exc}")
            job['done'] += 1
        if not job.get('stopRequested'):
            job['message'] = f"批量对齐完成：成功 {len(job['ok'])} 本，跳过 {len(job['skipped'])} 本，失败 {len(job['failed'])} 本。"
    finally:
        job['running'] = False
        job['current'] = ''
        if server.job.get('batch'):
            server.job['running'] = False


def batch_align(server, action, form):
    job = getattr(server, 'batch_job', None)
    if action == 'batch-align-status':
        return dict(job) if job else dict(running=False)
    if action == 'batch-align-stop':
        if job and job.get('running'):
            job['stopRequested'] = True
        return dict(job) if job else dict(running=False)
    if server.job.get('running') or (job and job.get('running')):
        raise ValueError('已有对齐任务正在运行，请稍后再试。')
    ids = json.loads(form.get('ids', '[]'))
    if not isinstance(ids, list):
        raise ValueError('绘本列表格式无效。')
    overwrite = form.get('overwrite') == 'yes'
    reports = server.root / 'reports'
    if reports.exists() and reports.resolve() != reports:
        raise ValueError('报告目录不能指向其他位置。')
    targets = []
    for bid in ids:
        book = server.books.get(bid)
        if not book or not book['audio']:
            continue
        if not overwrite and ((book['folder'] / 'page-cues.json').exists() or (reports / (bid + '-studio.json')).exists()):
            continue
        targets.append(book)
    if not targets:
        return dict(running=False, total=0, done=0, ok=[], skipped=[], failed=[],
                    message='当前分组没有待对齐的有声绘本（均已发布或已有草稿）。')
    job = dict(running=True, stopRequested=False, overwrite=overwrite, total=len(targets), done=0,
               current=targets[0]['title'], ok=[], skipped=[], failed=[],
               message=f'准备对齐 {len(targets)} 本绘本…')
    server.batch_job = job
    server.job = dict(running=True, batch=True, path=None, message='批量对齐中')
    Thread(target=_run_batch_align, args=(server, targets, job), daemon=True).start()
    return dict(job)
