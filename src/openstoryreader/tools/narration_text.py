"""Shared text and timestamp parsing for narration tools."""
import re

_ONES = ('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen '
         'sixteen seventeen eighteen nineteen').split()
_TENS = ('', '', 'twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy', 'eighty', 'ninety')


def _number(text):
    n = int(text)
    if n < 20:
        return [_ONES[n]]
    tens, ones = divmod(n, 10)
    return [_TENS[tens]] + ([_ONES[ones]] if ones else [])


def words(text):
    raw = re.findall(r"[a-z]+(?:'[a-z]+)?|\b\d{1,2}\b", text.lower().replace('’', "'"))
    result = []
    for w in raw:
        result.extend(_number(w) if w.isdigit() else [w])
    return result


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
