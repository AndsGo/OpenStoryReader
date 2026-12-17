"""Render only the reviewed examples for Windows hosts without the VC runtime."""
import base64
import json
from pathlib import Path

from openstoryreader.book_packages import read_package
from openstoryreader.reading_pages import render_book_page


def offline_html():
    root = Path(__file__).resolve().parents[1]
    books = []
    for folder in sorted((root/'src/openstoryreader/examples/books').iterdir()):
        book = read_package(folder)
        pages = []
        for route, seconds in book['readingPages']:
            image = render_book_page(book, folder/'book.pdf', *map(int, route.split('/')[1:]))
            pages.append([seconds, base64.b64encode(image).decode()])
        audio = base64.b64encode((folder/book['audio']).read_bytes()).decode() if book['audio'] else None
        books.append(dict(title=book['title'], pages=pages, audio=audio))
    language = (root/'src/openstoryreader'/'static/language.js').read_text('utf8')
    template = Path(__file__).with_name('offline.html').read_text('utf8')
    return template.replace('/*LANGUAGE*/', language).replace('/*BOOKS*/', json.dumps(books).replace('<', r'\u003c')).encode()


if __name__ == '__main__':
    Path('dist/OpenStoryReader/ReadSamples.html').write_bytes(offline_html())
