"""Offline glosses and word boxes in the coordinate system of the displayed sheet."""
import asyncio
import hashlib
from functools import lru_cache
from pathlib import Path
import re
import sys

import pymupdf as fitz


@lru_cache(maxsize=1)
def dictionary():
    with Path(__file__).with_name('english.tsv').open(encoding='utf-8') as stream:
        entries = dict(line.rstrip('\n').split('\t', 1) for line in stream)
    entries.update({
        'a': '一个；一（只、个、艘等）', 'the': '这、那；指前面说过的人或事物',
        'pip': '果核；皮普（人名）', 'sets': '放置；设定；sets sail 意为启航',
        'sail': '帆；乘船航行', 'fills': '充满；装满', 'wind': '风；缠绕',
        'finds': '找到；发现', 'friend': '朋友', 'what': '什么', 'can': '能；可以；罐头',
        'see': '看见；明白', 'train': '火车；训练', 'light': '光；灯；轻的',
        'are': '是；在（be 的一种形式）', 'home': '家；回家', 'good': '好的；不错的',
        'night': '夜晚；good night 意为晚安', 'lamp': '灯', 'lamps': '灯（复数）',
        'wakes': '醒来；唤醒', 'glow': '发出柔和的光', 'guide': '引导；向导', 'us': '我们（宾格）',
        "i'm": '我是', "it's": '它是；它已经', "can't": '不能', "don't": '不；不要',
    })
    return entries


def meaning(word):
    entries = dictionary()
    value = entries.get(word)
    if not value and word.endswith("'s"):
        value = entries.get(word[:-2])
    if value and value.isascii():
        value = entries.get(value)
    return value or ''


def dictation_words(boxes):
    # Use only recognized dictionary words, dropping publishing credits and stray OCR fragments.
    excluded = {'copyright', 'illustrated', 'illustrator', 'written', 'published', 'publisher',
                'photographs', 'photography', 'reserved', 'isbn', 'www', 'level', 'author'}
    tokens = [box[0].lower() for box in boxes]
    text = ' '.join(tokens)
    if any(marker in text for marker in ('photo credits', 'all rights reserved', 'word count',
                                         'this book belongs to', 'creative commons', 'translated by',
                                         'this story originates', 'illustration credits')):
        return []
    for marker in ('written by', 'illustrated by', 'adapted by', 'retold by'):
        text = text.partition(marker)[0]
    text = re.sub(r'\bleveled book [a-z]{1,2}\b|\benglish level\b', '', text)
    return [word for word in dict.fromkeys(text.split())
            if word not in excluded and 2 <= len(word) <= 20 and meaning(word)]


async def windows_boxes(pix):
    from winrt.windows.globalization import Language
    from winrt.windows.graphics.imaging import BitmapDecoder
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream

    engine = OcrEngine.try_create_from_language(Language('en-US'))
    if not engine:
        return []
    stream = InMemoryRandomAccessStream()
    writer = DataWriter(stream.get_output_stream_at(0))
    try:
        writer.write_bytes(pix.tobytes('png'))
        await writer.store_async()
        decoder = await BitmapDecoder.create_async(stream)
        result = await engine.recognize_async(await decoder.get_software_bitmap_async())
        boxes = []
        for line in result.lines:
            for word in line.words:
                r = word.bounding_rect
                boxes.append((word.text, fitz.Rect(r.x, r.y, r.x+r.width, r.y+r.height)))
        return boxes
    finally:
        writer.close()
        stream.close()


def normalize(items, clip, scene=False):
    boxes = []
    for raw, rect in items:
        raw = raw.replace("’", "'").replace("“", '"').replace("”", '"')
        word = raw.strip(".,!?;:()[]{}\"'“”‘…—-")
        if len(word) > 48 or not re.fullmatch("[a-zA-Z]+(?:'[a-zA-Z]+)?", word):
            if not scene or not re.search(r'\w', raw):
                continue
        if not clip.contains((rect.tl + rect.br) / 2):
            continue
        if scene and raw.isdigit() and (rect.y0-clip.y0)/clip.height > .9:
            continue
        rect &= clip
        if not rect.is_empty:
            boxes.append([raw if scene else word, (rect.x0-clip.x0)/clip.width, (rect.y0-clip.y0)/clip.height,
                          rect.width/clip.width, rect.height/clip.height])
    return boxes


def page_words(sheet, clip, scan, scene=False):
    def text_boxes(page, area):
        return normalize(((w[4], fitz.Rect(w[:4]) * page.rotation_matrix)
                          for w in page.get_text('words', sort=True)), area, scene)

    boxes = text_boxes(sheet, clip)
    if boxes or not scan:
        return boxes
    from .tools.narration import tessdata
    scale = min(3, 1500 / max(clip.width, clip.height))
    pix = sheet.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=clip)
    if sys.platform == 'win32':
        try:
            boxes = normalize(asyncio.run(windows_boxes(pix)), fitz.Rect(0, 0, pix.width, pix.height), scene)
        except (ImportError, OSError, RuntimeError):
            pass
    if not boxes and (data := tessdata()):
        try:
            with fitz.open('pdf', pix.pdfocr_tobytes(language='eng', tessdata=str(data))) as doc:
                boxes = text_boxes(doc[0], doc[0].rect)
        except RuntimeError:
            pass
    return boxes


def scenes(boxes):
    """Keep punctuation and original coordinates. Reject credits and incomplete fragments."""
    tokens = [b[0].strip(".,!?;:()[]{}\"'“”‘…—-").lower() for b in boxes]
    candidates = set(dictation_words([[w] for w in tokens]))
    sentences = []
    start = 0
    for end, box in enumerate(boxes, 1):
        if not re.search(r'[.!?]["\x27)]*$', box[0]):
            continue
        words = tokens[start:end]
        text = ' '.join(b[0] for b in boxes[start:end])
        offset, start = start, end
        if not (2 <= len(words) <= 28 and len(text) <= 200 and
                re.fullmatch(r"""[A-Za-z ,.!?;:'"()-]+""", text) and
                all(re.fullmatch("[a-z]+(?:'[a-z]+)?", w) for w in words) and
                candidates.intersection(words)):
            continue
        content = [w for w in dict.fromkeys(words) if w in candidates and w not in
                   'the is are was were and for with without that this they not you have would can we it to of in on at he she his her my'.split()]
        if not content:
            content = [w for w in words if w in candidates]
        sentences.append(dict(text=text, start=offset, end=end, targets=content,
                              key=hashlib.sha256(text.encode()).hexdigest()[:16],
                              whole=offset == 0 and (end == len(boxes) or
                                    ('level' in tokens[end:] and all(b[2] > .88 for b in boxes[end:])))))
    return dict(boxes=boxes, tokens=tokens, sentences=sentences)
