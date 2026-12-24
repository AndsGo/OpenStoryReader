"""Validate native package origins and omit Microsoft runtimes from the Windows ZIP."""
import ast
import hashlib
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT/'dist/OpenStoryReader/_internal'


def microsoft(name):
    return name.lower().startswith(('api-ms-', 'ext-ms-', 'ucrtbase', 'msvcp', 'vcruntime', 'concrt'))


def main():
    prefix = Path(sys.base_prefix).resolve()
    origins = {}
    deps = (
        'pymupdf', 'psutil', 'markupsafe', 'espeakng-loader',
        'kokoro-onnx', 'onnxruntime', 'numpy', 'phonemizer',
        'winrt-runtime', 'winrt-windows-foundation', 'winrt-windows-foundation-collections',
        'winrt-windows-globalization', 'winrt-windows-graphics-imaging',
        'winrt-windows-media-ocr', 'winrt-windows-storage-streams',
    )
    for dep in deps:
        try:
            package = distribution(dep)
        except PackageNotFoundError:
            continue
        for item in package.files or ():
            if item.suffix.lower() in ('.dll', '.pyd'):
                origins[Path(package.locate_file(item)).resolve()] = dep
    entries = ast.literal_eval((ROOT/'build/OpenStoryReader/COLLECT-00.toc').read_text('utf8'))[0]
    sources = {name:Path(src).resolve() for name,src,_ in entries if name.lower().endswith(('.dll','.pyd'))}
    rows = []
    if BUNDLE.resolve() != BUNDLE:
        raise SystemExit('Unexpected build output path')
    for file in sorted(BUNDLE.rglob('*')):
        if file.suffix.lower() not in ('.dll','.pyd'):
            continue
        name = file.relative_to(BUNDLE)
        if file.resolve() != file:
            raise SystemExit('Unexpected link in bundle')
        if microsoft(file.name):
            file.unlink()
            continue
        src = sources[str(name)]
        owner = origins.get(src)
        if src.parent in (prefix, prefix/'DLLs'):
            owner = 'CPython distribution'
        if not owner or src.read_bytes() != file.read_bytes():
            raise SystemExit(f'Unverified native component {name}')
        rows.append(f'{hashlib.sha256(file.read_bytes()).hexdigest()}  {name.as_posix()}  {owner}')
    if not rows:
        raise SystemExit('Empty native inventory')
    (BUNDLE.parent/'native.sha256').write_bytes(('\n'.join(rows)+'\n').encode())


if __name__ == '__main__':
    main()
