"""Shared text and timestamp parsing for narration tools."""
import re

_DIGITS = {
    '0': 'zero', '1': 'one', '2': 'two', '3': 'three', '4': 'four',
    '5': 'five', '6': 'six', '7': 'seven', '8': 'eight', '9': 'nine', '10': 'ten',
}


def words(text):
    raw = re.findall(r"[a-z]+(?:'[a-z]+)?|\b\d{1,2}\b", text.lower().replace('’', "'"))
    return [_DIGITS.get(w, w) for w in raw if not w.isdigit() or w in _DIGITS]


def seconds(value):
    h, m, s = value.replace(',', '.').split(':')
    return int(h) * 3600 + int(m) * 60 + float(s)


def transcript(path):
    tokens, times = [], []
    for block in path.read_text(encoding='utf-8-sig').strip().split('\n\n'):
        lines = block.splitlines()
        if len(lines) < 3 or ' --> ' not in lines[1]:
            continue
        start, end = map(seconds, lines[1].split(' --> '))
        segment = words(' '.join(lines[2:]))
        tokens.extend(segment)
        times.extend(start + (end - start) * i / len(segment) for i in range(len(segment)))
    return tokens, times
