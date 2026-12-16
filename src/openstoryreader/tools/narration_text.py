"""Shared text and timestamp parsing for narration tools."""
import re

def words(text):
    return re.findall(r"[a-z]+(?:'[a-z]+)?", text.lower().replace('’', "'"))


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
