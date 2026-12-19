"""Validate and publish one staged book."""
import argparse
import json
import mmap
from pathlib import Path
import re
import shutil
import struct
import subprocess
from tempfile import TemporaryDirectory

from ..book_packages import BOOK_ID, file_hash, read_package

_BITRATES = {
    (3, 3): (0, 32, 64, 96, 128, 160, 192, 224, 256, 288, 320, 352, 384, 416, 448),
    (3, 2): (0, 32, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 384),
    (3, 1): (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320),
    (2, 3): (0, 32, 48, 56, 64, 80, 96, 112, 128, 144, 160, 176, 192, 224, 256),
    (2, 2): (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160),
    (2, 1): (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160),
}
_RATES = {3: (44100, 48000, 32000), 2: (22050, 24000, 16000), 0: (11025, 12000, 8000)}


def _parse_frame(data, pos):
    if pos + 4 > len(data) or data[pos] != 0xFF or (data[pos + 1] & 0xE0) != 0xE0:
        return None
    b1, b2, b3 = data[pos + 1], data[pos + 2], data[pos + 3]
    ver, layer = (b1 >> 3) & 3, (b1 >> 1) & 3
    br_i, sr_i, pad, mode = (b2 >> 4) & 0xF, (b2 >> 2) & 3, (b2 >> 1) & 1, (b3 >> 6) & 3
    if ver == 1 or layer == 0 or not 1 <= br_i <= 14 or sr_i == 3:
        return None
    kbps = _BITRATES[(3 if ver == 3 else 2, layer)][br_i]
    rate = _RATES[ver][sr_i]
    if layer == 3:
        samples, size = 384, (12000 * kbps // rate + pad) * 4
    elif layer == 2:
        samples, size = 1152, 144000 * kbps // rate + pad
    else:
        samples = 1152 if ver == 3 else 576
        size = (samples // 8) * 1000 * kbps // rate + pad
    if size < 4 or pos + size > len(data):
        return None
    return ver, layer, rate, samples, size, mode


def probe_mp3(path):
    """Pure-Python MP3 validation and duration parser (fallback when ffprobe is unavailable)."""
    length = Path(path).stat().st_size
    if length < 4:
        raise ValueError('无法读取 MP3。')
    with open(path, 'rb') as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
        pos = 0
        while pos + 10 <= length and data[pos:pos + 3] == b'ID3':
            if any(b & 0x80 for b in data[pos + 6:pos + 10]):
                break
            tag_size = ((data[pos + 6] << 21) | (data[pos + 7] << 14)
                        | (data[pos + 8] << 7) | data[pos + 9])
            pos += 10 + tag_size + (10 if data[pos + 5] & 0x10 else 0)
        end = length - 128 if length >= 128 and data[length - 128:length - 125] == b'TAG' else length
        limit = min(end, pos + 65536)
        first = None
        while pos < limit:
            sync = data.find(b'\xff', pos, limit)
            if sync < 0:
                break
            frame = _parse_frame(data, sync)
            if frame:
                nxt = sync + frame[4]
                if nxt == end or nxt == length or (nxt + 4 <= end and _parse_frame(data, nxt)):
                    first = (sync, frame)
                    break
            pos = sync + 1
        if not first:
            raise ValueError('无法读取 MP3。')
        sync, (ver, layer, rate, samples, size, mode) = first
        if layer == 1:
            side = (17 if mode == 3 else 32) if ver == 3 else (9 if mode == 3 else 17)
            xing = sync + 4 + side
            if xing + 12 <= sync + size and data[xing:xing + 4] in (b'Xing', b'Info'):
                flags = struct.unpack('>I', data[xing + 4:xing + 8])[0]
                if flags & 1:
                    frames = struct.unpack('>I', data[xing + 8:xing + 12])[0]
                    if frames > 0:
                        total_samples = frames * samples
                        # Trim LAME/Lavf encoder delay and padding when present (24 bits at offset +141).
                        if (xing + 144 <= sync + size
                                and data[xing + 120:xing + 124] in (b'LAME', b'Lavf', b'Lavc', b'GOGO')):
                            packed = (data[xing + 141] << 16) | (data[xing + 142] << 8) | data[xing + 143]
                            trim = ((packed >> 12) & 0xFFF) + (packed & 0xFFF)
                            if 0 < trim < total_samples:
                                total_samples -= trim
                        return total_samples / rate
            vbri = sync + 36
            if vbri + 18 <= sync + size and data[vbri:vbri + 4] == b'VBRI':
                frames = struct.unpack('>I', data[vbri + 14:vbri + 18])[0]
                if frames > 0:
                    return frames * samples / rate
        duration = 0.0
        cur = sync
        while cur + 4 <= end:
            frame = _parse_frame(data, cur)
            if not frame:
                break
            duration += frame[3] / frame[2]
            cur += frame[4]
        if duration <= 0:
            raise ValueError('Expected a playable MP3')
        return duration


def probe_audio(path):
    try:
        probe = subprocess.run(
            ['ffprobe', '-v', 'error', '-show_entries', 'format=duration,format_name',
             '-of', 'json', '-protocol_whitelist', 'file', str(path)], capture_output=True, check=True, timeout=30)
    except FileNotFoundError:
        return probe_mp3(path)
    except subprocess.SubprocessError:
        raise ValueError('无法读取 MP3。')
    info = json.loads(probe.stdout)['format']
    duration = float(info.get('duration', 0))
    if info['format_name'] != 'mp3' or duration <= 0:
        raise ValueError('Expected a playable MP3')
    return duration


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('staged', help='Folder name inside inbox/')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    inbox = (args.root / 'inbox').resolve()
    staged = (inbox / args.staged).resolve()
    if staged.parent != inbox:
        parser.error('Select one folder inside inbox/')
    try:
        book = read_package(staged)
        if not re.fullmatch(BOOK_ID, book['id']):
            raise ValueError('Use a new-series ID such as STORY-0001 for inbox imports')
        names = ['book.json', 'book.pdf']
        if book['audio']:
            names.append(book['audio'])
            duration = probe_audio(staged / book['audio'])
            if any(t is not None and t >= duration for _, t in book['readingPages']):
                raise ValueError('Cue lies outside the narration')
        if (staged / 'page-cues.json').exists():
            names.append('page-cues.json')
        shelf = args.root / 'books'
        target = shelf / book['id']
        if target.exists():
            existing = {n for n in names + ['narration.mp3', 'page-cues.json'] if (target / n).is_file()}
            if existing == set(names) and all(file_hash(staged / n) == file_hash(target / n) for n in names):
                print(f"Already on shelf: {book['id']}")
                return
            raise ValueError(f"Book ID already exists: {book['id']}")
        print(f"{book['id']} | {book['pdfPages']} PDF pages | {len(book['readingPages'])} reading pages")
        if args.check:
            return
        shelf.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix='.import-', dir=shelf) as temp:
            package = Path(temp) / book['id']
            package.mkdir()
            for name in names:
                shutil.copy2(staged / name, package / name)
            read_package(package)
            package.rename(target)
        print(f"Published: {target}")
    except (OSError, ValueError, RuntimeError, TypeError, KeyError, subprocess.SubprocessError) as error:
        parser.exit(1, f'{error}\n')


if __name__ == '__main__':
    main()
