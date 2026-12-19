"""Validate, export and import shareable OpenStoryReader book packages (.osr.zip / .osr-cues.zip)."""
import argparse
import json
import math
from pathlib import Path
import re
import shutil
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo

from ..book_packages import BOOK_ID, LAYOUTS, PACKAGE_ID, _media_hash, discover_packages, file_hash, read_package
from ..reading_pages import _render_lock
from .import_book import probe_audio

ALLOWED_FILES = frozenset({'book.json', 'book.pdf', 'narration.mp3', 'page-cues.json'})
PRIVATE_KEYS = ('originalPdf', 'originalAudio', 'migration')
MAX_ARCHIVE_BYTES = 1024 * 1024 * 1024
MAX_ARCHIVE_ENTRIES = 4096


def _looks_local_path(value):
    if not isinstance(value, str):
        return False
    return '\\' in value or value.startswith('/') or bool(re.match(r'^[A-Za-z]:[/\\]', value))


def sanitize_manifest(manifest):
    """Return a share-safe copy of book.json without local paths or legacy private fields."""
    clean = dict(manifest)
    if clean.get('migration') and 'autoRotate' not in clean:
        clean['autoRotate'] = True
    for key in PRIVATE_KEYS:
        clean.pop(key, None)
    if _looks_local_path(clean.get('source', '')):
        clean['source'] = 'Community package'
    return clean


def _write_json(path, data):
    with TemporaryDirectory(dir=path.parent) as tmp:
        staged = Path(tmp) / path.name
        staged.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        staged.replace(path)


def validate_folder(folder, *, strict=False):
    """Validate one book folder. Returns (ok, errors, warnings)."""
    folder = Path(folder)
    errors, warnings = [], []
    if not folder.is_dir():
        return False, ['Book folder does not exist'], []
    for item in folder.iterdir():
        if item.is_symlink():
            errors.append(f'Symlink not allowed: {item.name}')
        elif item.name not in ALLOWED_FILES:
            (errors if strict else warnings).append(f'Unexpected file: {item.name}')
    try:
        with _render_lock:
            book = read_package(folder)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        return False, errors + [str(exc)], warnings
    if book['id'] != folder.name:
        errors.append(f"Folder name {folder.name!r} does not match book id {book['id']!r}")
    if not re.fullmatch(BOOK_ID, book['id']):
        warnings.append(f"Legacy book ID {book['id']!r}; new shared books should use SERIES-0001 format")
    manifest = book['_manifest']
    for key in PRIVATE_KEYS:
        if key in manifest:
            (errors if strict else warnings).append(f'Private field present: {key}')
    if _looks_local_path(manifest.get('source', '')):
        (errors if strict else warnings).append('source appears to contain a local filesystem path')
    if strict and not manifest.get('license'):
        warnings.append('Missing recommended license field (e.g. CC-BY-4.0)')
    if book['audio']:
        try:
            duration = probe_audio(folder / book['audio'])
            if any(t is not None and t >= duration for _, t in book['readingPages']):
                errors.append('One or more page cues lie outside narration duration')
        except ValueError as exc:
            errors.append(str(exc))
    return not errors, errors, warnings


def _add_bytes(archive, arcname, payload):
    info = ZipInfo(arcname)
    info.compress_type = ZIP_DEFLATED
    archive.writestr(info, payload, compress_type=ZIP_DEFLATED)


def export_books(folders, dest, *, cues_only=False):
    """Export one or more validated book folders to a clean .osr.zip or .osr-cues.zip."""
    exported = []
    skipped = []
    prepared = []
    for folder in folders:
        folder = Path(folder)
        with _render_lock:
            book = read_package(folder)
        cues_path = folder / 'page-cues.json'
        if cues_only and not cues_path.is_file():
            skipped.append(book['id'])
            continue
        clean = sanitize_manifest(book['_manifest'])
        prepared.append((book['id'], folder, clean, book['audio'], cues_path.is_file()))
    if not prepared:
        raise ValueError('没有可导出的绘本。' if not cues_only else '所选绘本没有已发布的翻页时间表。')

    def write_into(target):
        with ZipFile(target, 'w', ZIP_DEFLATED) as archive:
            for bid, folder, clean, audio_name, has_cues in prepared:
                prefix = f'books/{bid}/'
                _add_bytes(archive, prefix + 'book.json',
                           (json.dumps(clean, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
                if has_cues:
                    _add_bytes(archive, prefix + 'page-cues.json', (folder / 'page-cues.json').read_bytes())
                if not cues_only:
                    archive.write(folder / 'book.pdf', prefix + 'book.pdf', compress_type=ZIP_DEFLATED)
                    if audio_name:
                        archive.write(folder / audio_name, prefix + audio_name, compress_type=ZIP_DEFLATED)
                exported.append(bid)

    if isinstance(dest, (str, Path)):
        out = Path(dest)
        out.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=out.parent) as tmp:
            staged = Path(tmp) / out.name
            write_into(staged)
            staged.replace(out)
    else:
        write_into(dest)
    return dict(count=len(exported), cuesOnly=cues_only, books=exported, skipped=skipped)


def _safe_zip_groups(archive):
    """Validate ZIP entries and group allowed book files by book prefix."""
    infos = archive.infolist()
    if len(infos) > MAX_ARCHIVE_ENTRIES:
        raise ValueError('压缩包内文件数量过多。')
    total = 0
    groups = {}
    for info in infos:
        name = info.filename
        if '\\' in name or ':' in name or name.startswith('/') or '..' in name.split('/'):
            raise ValueError(f'压缩包路径异常：{name}')
        if ((info.external_attr >> 16) & 0o170000) == 0o120000:
            raise ValueError(f'压缩包不能包含符号链接：{name}')
        if info.is_dir():
            continue
        total += info.file_size
        if total > MAX_ARCHIVE_BYTES:
            raise ValueError('压缩包解压体积超过上限（1 GiB）。')
        parts = [p for p in name.split('/') if p]
        if any(p.startswith('.') or p == '__MACOSX' for p in parts):
            continue
        if len(parts) == 1 and parts[0] in ALLOWED_FILES:
            groups.setdefault('', {})[parts[0]] = info
        elif len(parts) == 3 and parts[0] == 'books' and parts[2] in ALLOWED_FILES:
            groups.setdefault(parts[1], {})[parts[2]] = info
        elif len(parts) == 2 and parts[1] in ALLOWED_FILES:
            groups.setdefault(parts[0], {})[parts[1]] = info
    return {k: v for k, v in groups.items() if 'book.json' in v}


def _apply_cues_recipe(root, target_book, recipe_manifest, recipe_cues, server_books=None):
    folder = target_book['folder']
    audio = folder / target_book['audio']
    duration = probe_audio(audio)
    orig_manifest = json.loads((folder / 'book.json').read_text(encoding='utf-8-sig'))
    updated = dict(orig_manifest)
    for key in ('layout', 'pageLayouts', 'readingOrder', 'autoRotate'):
        if key in recipe_manifest:
            updated[key] = recipe_manifest[key]
    with TemporaryDirectory(prefix='.cues-', dir=folder.parent) as tmp:
        stage = Path(tmp)
        shutil.copyfile(folder / 'book.pdf', stage / 'book.pdf')
        shutil.copyfile(audio, stage / 'narration.mp3')
        _write_json(stage / 'book.json', updated)
        _write_json(stage / 'page-cues.json', recipe_cues)
        with _render_lock:
            checked = read_package(stage)
    if any(t is not None and t >= duration for _, t in checked['readingPages']):
        raise ValueError('时间点超出当前音频时长。')
    timing = folder / 'page-cues.json'
    if timing.exists():
        reports = root / 'reports'
        reports.mkdir(parents=True, exist_ok=True)
        backup = reports / f"{target_book['id']}-backup-{uuid4().hex}.json"
        backup.write_bytes(timing.read_bytes())
    if updated != orig_manifest:
        _write_json(folder / 'book.json', updated)
    _write_json(timing, recipe_cues)
    with _render_lock:
        refreshed = read_package(folder)
    if server_books is not None:
        server_books[target_book['id']] = refreshed | dict(folder=folder)
    return target_book['id']


def import_archive(archive_path, root, *, server_books=None):
    """Import a .osr.zip full pack or apply a .osr-cues.zip timing recipe into root/books."""
    root = Path(root).resolve()
    shelf = root / 'books'
    shelf.mkdir(parents=True, exist_ok=True)
    if shelf.resolve().parent != root:
        raise ValueError('books 目录路径异常。')

    existing = server_books if server_books is not None else {b['id']: b for b in discover_packages(root)}
    by_pdf = {}
    by_pair = {}
    for b in existing.values():
        ph = _media_hash(b['folder'] / 'book.pdf')
        by_pdf[ph] = b
        if b['audio']:
            ah = _media_hash(b['folder'] / b['audio'])
            by_pair[(ph, ah)] = b

    imported, cues_applied, skipped, errors = [], [], [], []
    try:
        zf = ZipFile(archive_path)
    except BadZipFile:
        raise ValueError('文件不是有效的 ZIP 绘本包。')

    with zf:
        groups = _safe_zip_groups(zf)
        if not groups:
            raise ValueError('压缩包内未找到有效的 book.json。')
        for label, entries in sorted(groups.items()):
            try:
                manifest = sanitize_manifest(json.loads(zf.read(entries['book.json']).decode('utf-8-sig')))
                if not isinstance(manifest, dict):
                    raise ValueError('book.json 格式错误。')
                if 'book.pdf' not in entries:
                    if 'page-cues.json' not in entries:
                        raise ValueError('缺少 book.pdf 或 page-cues.json。')
                    recipe_cues = json.loads(zf.read(entries['page-cues.json']).decode('utf-8-sig'))
                    pair = (recipe_cues.get('pdfSha256'), recipe_cues.get('audioSha256'))
                    target = by_pair.get(pair)
                    if not target:
                        skipped.append(f"{manifest.get('title') or label}：书库中未找到匹配的 PDF/MP3")
                        continue
                    bid = _apply_cues_recipe(root, target, manifest, recipe_cues, server_books=server_books)
                    cues_applied.append(bid)
                    continue

                with TemporaryDirectory(prefix='.pack-', dir=shelf) as tmp:
                    stage = Path(tmp)
                    for fname in ('book.pdf', 'narration.mp3', 'page-cues.json'):
                        if fname in entries:
                            with zf.open(entries[fname]) as src, (stage / fname).open('wb') as dst:
                                shutil.copyfileobj(src, dst)
                    pdf_digest = file_hash(stage / 'book.pdf')
                    if pdf_digest in by_pdf:
                        dup = by_pdf[pdf_digest]
                        skipped.append(f"{manifest.get('title') or label}：已存在（{dup['id']}）")
                        continue
                    key = manifest.get('id', '')
                    if not isinstance(key, str) or not re.fullmatch(PACKAGE_ID, key) or (shelf / key).exists():
                        key = 'LOCAL-' + str(uuid4().int)[:12]
                        manifest['id'] = key
                    manifest.setdefault('edition', '1')
                    manifest.setdefault('source', 'Community package')
                    manifest.setdefault('language', 'en')
                    if manifest.get('layout') not in LAYOUTS:
                        manifest['layout'] = 'single'
                    _write_json(stage / 'book.json', manifest)
                    if (stage / 'narration.mp3').is_file():
                        duration = probe_audio(stage / 'narration.mp3')
                        manifest.setdefault('audioDurationSeconds', duration)
                        _write_json(stage / 'book.json', manifest)
                    with _render_lock:
                        book = read_package(stage)
                    if book['audio']:
                        duration = probe_audio(stage / book['audio'])
                        if any(t is not None and t >= duration for _, t in book['readingPages']):
                            raise ValueError('翻页时间点超出音频时长。')
                    target = shelf / key
                    stage.rename(target)
                    loaded = book | dict(folder=target)
                    by_pdf[pdf_digest] = loaded
                    if loaded['audio']:
                        by_pair[(pdf_digest, _media_hash(target / loaded['audio']))] = loaded
                    if server_books is not None:
                        server_books[key] = loaded
                    imported.append(key)
            except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
                errors.append(f"{label or 'book'}：{exc}")

    return dict(imported=imported, cuesApplied=cues_applied, skipped=skipped, errors=errors)


def validate_archive(archive_path, *, strict=False):
    """Validate a .osr.zip / .osr-cues.zip archive without importing it."""
    errors, warnings = [], []
    try:
        zf = ZipFile(archive_path)
    except BadZipFile:
        return False, ['Not a valid ZIP archive'], []
    with zf:
        try:
            groups = _safe_zip_groups(zf)
        except ValueError as exc:
            return False, [str(exc)], []
        if not groups:
            return False, ['No book.json found in archive'], []
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            for label, entries in sorted(groups.items()):
                if 'book.pdf' not in entries:
                    if 'page-cues.json' not in entries:
                        errors.append(f'{label}: missing book.pdf and page-cues.json')
                        continue
                    try:
                        manifest = json.loads(zf.read(entries['book.json']).decode('utf-8-sig'))
                        cues = json.loads(zf.read(entries['page-cues.json']).decode('utf-8-sig'))
                        if not isinstance(cues.get('pdfSha256'), str) or not isinstance(cues.get('audioSha256'), str):
                            errors.append(f'{label}: cues recipe missing media hashes')
                        if not isinstance(cues.get('cues'), dict) or not cues['cues']:
                            errors.append(f'{label}: cues recipe has empty cues')
                        for key in PRIVATE_KEYS:
                            if key in manifest:
                                (errors if strict else warnings).append(f'{label}: private field {key}')
                    except (ValueError, KeyError, UnicodeDecodeError) as exc:
                        errors.append(f'{label}: {exc}')
                    continue
                folder_name = label or 'BOOK-0001'
                sub = base / folder_name
                sub.mkdir(parents=True, exist_ok=True)
                for fname, info in entries.items():
                    with zf.open(info) as src, (sub / fname).open('wb') as dst:
                        shutil.copyfileobj(src, dst)
                ok, errs, warns = validate_folder(sub, strict=strict)
                errors.extend(f'{folder_name}: {e}' for e in errs)
                warnings.extend(f'{folder_name}: {w}' for w in warns)
    return not errors, errors, warnings


def _select_folders(root, ids=None, series=None, level=None):
    shelf = Path(root).resolve() / 'books'
    if not shelf.is_dir():
        raise ValueError(f'Missing books/ directory in {root}')
    wanted = set(ids or ())
    result = []
    for manifest in sorted(shelf.glob('*/book.json')):
        if manifest.parent.name.startswith('.'):
            continue
        if wanted and manifest.parent.name not in wanted:
            continue
        data = json.loads(manifest.read_text(encoding='utf-8-sig'))
        if series and data.get('series') != series:
            continue
        if level and data.get('level') != level:
            continue
        result.append(manifest.parent)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='cmd', required=True)

    p_val = sub.add_parser('validate', help='Validate a book folder, library root, or .osr.zip archive')
    p_val.add_argument('target', type=Path)
    p_val.add_argument('--strict', action='store_true', help='Treat private fields and extra files as errors')

    p_exp = sub.add_parser('export', help='Export clean shareable .osr.zip or .osr-cues.zip')
    p_exp.add_argument('root', type=Path, help='Library root containing books/')
    p_exp.add_argument('--out', type=Path, required=True)
    p_exp.add_argument('--id', action='append', dest='ids', help='Book ID to include (repeatable)')
    p_exp.add_argument('--series', help='Filter by series')
    p_exp.add_argument('--level', help='Filter by level')
    p_exp.add_argument('--cues-only', action='store_true', help='Export book.json + page-cues.json only (no PDF/MP3)')

    p_imp = sub.add_parser('import', help='Import .osr.zip or apply .osr-cues.zip into a library')
    p_imp.add_argument('archive', type=Path)
    p_imp.add_argument('--root', type=Path, required=True)

    args = parser.parse_args(argv)
    try:
        if args.cmd == 'validate':
            target = args.target.resolve()
            if target.is_file():
                ok, errs, warns = validate_archive(target, strict=args.strict)
                checked = 1
            elif (target / 'book.json').is_file():
                ok, errs, warns = validate_folder(target, strict=args.strict)
                checked = 1
            elif (target / 'books').is_dir():
                errs, warns, checked = [], [], 0
                for folder in _select_folders(target):
                    checked += 1
                    _, e, w = validate_folder(folder, strict=args.strict)
                    errs.extend(f'{folder.name}: {m}' for m in e)
                    warns.extend(f'{folder.name}: {m}' for m in w)
                ok = not errs
            else:
                raise ValueError(f'Not a book folder, library root, or archive: {target}')
            for w in warns:
                print(f'WARN: {w}')
            for e in errs:
                print(f'ERROR: {e}', file=sys.stderr)
            print(f'Checked {checked} item(s): {"OK" if ok else "FAILED"} ({len(errs)} error(s), {len(warns)} warning(s))')
            return 0 if ok else 1

        if args.cmd == 'export':
            folders = _select_folders(args.root, ids=args.ids, series=args.series, level=args.level)
            res = export_books(folders, args.out, cues_only=args.cues_only)
            print(f"Exported {res['count']} book(s) to {args.out}" + (' (cues-only)' if res['cuesOnly'] else ''))
            return 0

        if args.cmd == 'import':
            res = import_archive(args.archive, args.root)
            print(f"Imported: {len(res['imported'])}, cues applied: {len(res['cuesApplied'])}, "
                  f"skipped: {len(res['skipped'])}, errors: {len(res['errors'])}")
            for msg in res['skipped']:
                print(f'SKIP: {msg}')
            for msg in res['errors']:
                print(f'ERROR: {msg}', file=sys.stderr)
            return 1 if res['errors'] else 0
    except (OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
