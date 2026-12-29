"""Segment-wise narration alignment.

Speech is split on pauses, every segment is transcribed on its own, and the page texts are matched to the
segments with a monotonic dynamic program. Extra narration that is not printed in the book (introductions,
"Connections / Writing and Art" outros) is simply skipped instead of shifting every later page.
"""
from difflib import SequenceMatcher
from pathlib import Path
import re
import subprocess
import tempfile

from .narration_text import words

MAX_SEGMENTS = 140
MAX_SECONDS = 420
STOP = frozenset('the a an my this that is are and i you we it to of in on our her his can'.split())


def speech_segments(audio_path):
    audio = str(Path(audio_path).resolve())
    probe = subprocess.run([
        'ffmpeg', '-nostdin', '-hide_banner', '-nostats', '-loglevel', 'info',
        '-protocol_whitelist', 'file', '-i', audio,
        '-af', 'silencedetect=n=-42dB:d=0.32', '-f', 'null', '-',
    ], capture_output=True, timeout=120)
    text = (probe.stderr or b'').decode(errors='replace')
    match = re.search(r'Duration: (\d+):(\d+):([0-9.]+)', text)
    if not match:
        return [], 0.0
    duration = int(match[1]) * 3600 + int(match[2]) * 60 + float(match[3])
    segments, cursor, open_start = [], 0.0, None
    for kind, value in re.findall(r'silence_(start|end): (-?[0-9.]+)', text):
        value = max(0.0, float(value))
        if kind == 'start':
            open_start = value
            if value - cursor >= 0.2:
                segments.append((cursor, value))
        else:
            cursor = value
            open_start = None
    if open_start is None and duration - cursor >= 0.2:
        segments.append((cursor, duration))
    return segments, duration


def _cut(audio_path, start, end, folder):
    clip = Path(folder) / 'clip.mp3'
    begin = max(0.0, start - 0.15)
    subprocess.run([
        'ffmpeg', '-nostdin', '-hide_banner', '-loglevel', 'error', '-y',
        '-protocol_whitelist', 'file', '-ss', f'{begin:.3f}', '-t', f'{end - begin + 0.35:.3f}',
        '-i', str(Path(audio_path).resolve()), '-c', 'copy', str(clip),
    ], capture_output=True, timeout=60)
    return clip


def hear_segments(audio_path, segments, model, device, transcribe, progress=lambda m: None):
    heard = []
    with tempfile.TemporaryDirectory() as folder:
        for index, (start, end) in enumerate(segments):
            progress(f'逐段识别朗读 {index + 1} / {len(segments)}')
            clip = _cut(audio_path, start, end, folder)
            try:
                spoken = transcribe(clip, model, device)[0] if clip.is_file() else []
            except ValueError:
                spoken = []
            heard.append(spoken)
    return heard


def _ratio(a, b):
    return SequenceMatcher(None, a, b).ratio()


def opening_score(opening, heard):
    if not opening or not heard:
        return 0.0
    used = opening[:max(2, min(len(opening), len(heard) + 1))]
    total = gain = 0.0
    for word in used:
        weight = 0.25 if word in STOP else 1.0
        best = max(_ratio(word, h) for h in heard[:len(used) + 4])
        total += weight
        gain += weight * (best if best >= 0.62 else 0.0)
    return gain / total if total else 0.0


def match_pages(pages, heard, threshold=0.55):
    """pages: list of opening-word lists. Returns {page_index: segment_index}, strictly increasing."""
    n, m = len(pages), len(heard)
    score = [[0.0] * m for _ in range(n)]
    for i, opening in enumerate(pages):
        for j in range(m):
            score[i][j] = opening_score(opening[:6], heard[j])
    # cum[j] = best (value, pointer) over matches placed in earlier pages and segments < j.
    cum = [(0.0, None)] * (m + 1)
    for i in range(n):
        row = [None] * m
        for j in range(m):
            if score[i][j] >= threshold:
                value = cum[j][0] + (score[i][j] - threshold + 0.05)
                row[j] = (value, (i, j, cum[j][1]))
        updated = [cum[0]]
        for j in range(1, m + 1):
            best = max(cum[j], updated[j - 1], row[j - 1] or (-1.0, None), key=lambda item: item[0])
            updated.append(best)
        cum = updated
    chain = cum[m][1]
    matched = {}
    while chain:
        i, j, chain = chain
        matched[i] = j
    return matched, score


def fill_gaps(matched, count, segments, hints, route_of, heard=None):
    """Assign still-unmatched pages: exact free-segment counts first, then forced-alignment hints.

    Segments that look like long extra narration (4+ heard words that matched nothing) are never used."""
    heard = heard or [[] for _ in segments]
    result = dict(matched)
    anchors = [(-1, -1)] + sorted(result.items()) + [(count, len(segments))]
    for (pa, sa), (pb, sb) in zip(anchors, anchors[1:]):
        pages = list(range(pa + 1, pb))
        free = [s for s in range(sa + 1, sb) if len(heard[s]) < 4]
        if not pages or not free:
            continue
        if pa >= 0 and pb < count and len(pages) == len(range(sa + 1, sb)) == len(free):
            result.update(zip(pages, free))
            continue
        last = sa
        for page in pages:
            hint = hints.get(route_of[page])
            if hint is None:
                continue
            options = [s for s in free if s > last]
            if not options:
                continue
            nearest = min(options, key=lambda s: abs(segments[s][0] - hint))
            if abs(segments[nearest][0] - hint) <= 0.8:
                result[page] = nearest
                last = nearest
    return result


def page_ends(story, matched, segments, heard, times):
    """Where each page's own narration stops, so closing remarks are never played with the last page."""
    ends = {}
    order = [page for page in sorted(matched) if story[page][0] in times]
    for position, page in enumerate(order):
        seg = matched[page]
        following = matched[order[position + 1]] if position + 1 < len(order) else None
        limit = following if following is not None else min(len(segments), seg + 3)
        need = max(1, round(len(story[page][1]) * 0.85))
        last, count = seg, len(heard[seg])
        while count < need and last + 1 < limit and segments[last + 1][0] - segments[last][1] < 1.2:
            last += 1
            count += len(heard[last])
        end = segments[last][1] + 0.2
        if following is not None:
            end = min(end, segments[following][0] - 0.05)
        start = times[story[page][0]]
        if end > start + 0.3:
            ends[story[page][0]] = round(end, 3)
    return ends


def align_segments(texts, audio_path, model, device, transcribe, hints=None, progress=lambda m: None):
    """texts: [(route, text, source, has_story)]. Returns rows like align() or None when unreliable."""
    story = [(i, words(text)) for i, (_, text, _, has_story) in enumerate(texts) if has_story and words(text)]
    if len(story) < 2:
        return None
    segments, duration = speech_segments(audio_path)
    if not segments or len(segments) > MAX_SEGMENTS or duration > MAX_SECONDS:
        return None
    heard = hear_segments(audio_path, segments, model, device, transcribe, progress)
    matched, _ = match_pages([w for _, w in story], heard)
    route_of = [texts[i][0] for i, _ in story]
    matched = fill_gaps(matched, len(story), segments, hints or {}, route_of, heard)
    if len(matched) < max(2, round(len(story) * 0.6)):
        return None
    times, context = {}, {}
    previous = -1.0
    for page in sorted(matched):
        seg = matched[page]
        moment = round(segments[seg][0], 3)
        if moment <= previous:
            continue
        previous = moment
        times[story[page][0]] = moment
        context[story[page][0]] = ' '.join(heard[seg])
    ends = page_ends(story, matched, segments, heard, times)
    rows = []
    for i, (route, text, source, _) in enumerate(texts):
        rows.append(dict(route=route, textSource=source, opening=' '.join(words(text)[:12]),
                         candidateSeconds=times.get(i), endSeconds=ends.get(i),
                         transcriptContext=context.get(i, ''), status='pending', seconds=None))
    return rows
