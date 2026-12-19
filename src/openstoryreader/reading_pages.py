"""Reading order, narration timing and rendering for PDF pages and spreads."""
from functools import lru_cache
from threading import Lock

import pymupdf as fitz

from .vocabulary import page_words

_render_lock = Lock()


def render_book_page(book, pdf, page, part=None, lookup=False):
    with _render_lock:
        return render_page(pdf, pdf.stat().st_mtime_ns, bool(book.get("autoRotate") or book.get("migration")), page_layout(book, page), page, part, lookup)


@lru_cache(maxsize=96)
def render_page(pdf, modified, detect_rotation, layout, page, part=None, lookup=False):
    with fitz.open(pdf) as doc:
        sheet = doc[page - 1]
        rect = sheet.rect
        middle = rect.height / 2
        rotations = None
        if detect_rotation and rect.height > rect.width and sheet.rotation == 0:
            votes = [[0, 0], [0, 0]]
            for block in sheet.get_text('dict', flags=fitz.TEXTFLAGS_TEXT)['blocks']:
                for line in block.get('lines', []):
                    dx = line['dir'][0]
                    if abs(dx) < 0.9:
                        continue
                    _, top, _, bottom = line['bbox']
                    votes[(top + bottom) / 2 >= middle][dx < 0] += sum(
                        char.isalpha() for span in line['spans'] for char in span['text']
                    )
            rotations = [int(reverse >= 4 and reverse >= 3 * forward) * 180
                         for forward, reverse in votes]
            if not all(sum(half) >= 4 for half in votes):
                rotations = None
        clip = sheet.rect
        if part is not None:
            halves = halves_for_layout(sheet.rect, layout)
            if not halves:
                raise FileNotFoundError('Page is not split')
            clip = halves[part]
        scale = min(3, 1500 / max(clip.width, clip.height))
        matrix = fitz.Matrix(scale, scale)
        if not rotations or not any(rotations):
            if lookup:
                return page_words(sheet, clip, lookup in ('scan', 'scene'), lookup == 'scene')
            return sheet.get_pixmap(matrix=matrix, clip=clip, alpha=False).tobytes('jpeg')
        with fitz.open() as display:
            upright = display.new_page(width=rect.width, height=rect.height)
            halves = (fitz.Rect(0, 0, rect.width, middle),
                      fitz.Rect(0, middle, rect.width, rect.height))
            for half, rotation in zip(halves, rotations):
                upright.show_pdf_page(half, doc, page - 1, clip=half, rotate=rotation)
            if lookup:
                return page_words(upright, clip, lookup in ('scan', 'scene'), lookup == 'scene')
            return upright.get_pixmap(matrix=matrix, clip=clip, alpha=False).tobytes('jpeg')


def page_halves(rect, book=None, page=None):
    return halves_for_layout(rect, page_layout(book, page))


def page_layout(book, page):
    if book is None:
        return None
    return book.get('pageLayouts', {}).get(str(page), book.get('layout'))


def halves_for_layout(rect, layout):
    ratio = rect.width / rect.height
    # The print spreads use letter sheets. The landscape screen editions are wider.
    if layout == 'horizontal' or (layout is None and 1.24 <= ratio <= 1.34):
        middle = (rect.x0 + rect.x1) / 2
        return (fitz.Rect(rect.x0, rect.y0, middle, rect.y1),
                fitz.Rect(middle, rect.y0, rect.x1, rect.y1))
    if layout == 'vertical' or (layout is None and .74 <= ratio <= .80):
        middle = (rect.y0 + rect.y1) / 2
        return (fitz.Rect(rect.x0, rect.y0, rect.x1, middle),
                fitz.Rect(rect.x0, middle, rect.x1, rect.y1))
    return ()
