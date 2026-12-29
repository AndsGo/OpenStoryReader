"""Anchored narration alignment.

1. The recording is split on pauses and every short segment is transcribed, giving word times that are
   accurate to about one second.
2. Page texts are matched to that transcript with a local word alignment (Smith-Waterman). Narration that
   is not printed in the book is skipped, and every page gets a coarse time window (anchor).
3. A CTC forced alignment with a garbage ("star") state places each page inside its window precisely.
   The star state absorbs intros, outros, music and sound effects instead of stretching the next page.
4. Every page clip is transcribed again. Only pages whose clip really says the page text are verified;
   dictation, repeat and shadowing use original audio for verified pages only.
"""
from difflib import SequenceMatcher
import math
from pathlib import Path
import re
import subprocess
import tempfile

from .narration_text import words

STOP = frozenset('the a an my this that is are and i you we it to of in on our her his can at for with'.split())
BOILER_WORDS = frozenset('leveled book level books reading written illustrated www readinga com word count visit '
                         'thousands materials focus question words know correlation fountas pinnell recovery dra '
                         'rights reserved benchmark lexile'.split())
BOILER_PHRASES = ('written by', 'illustrated by', 'readinga-z', 'reading a-z', 'www.', 'word count', 'words to know',
                  'focus question', 'leveled book', 'rights reserved', 'correlation', 'fountas', 'visit ',
                  'photo credit', 'credits:')
MAX_SECONDS = 900


def _compact(text):
    return ''.join(words(text))


def clean_sentences(sentences, title='', level=''):
    """Remove credit/cover sentences and footer fragments ("The Zoo • Level aa Benchmark") from page sentences."""
    result = []
    level = (level or '').strip()
    for sentence in sentences:
        low = sentence.lower()
        if any(p in low for p in BOILER_PHRASES):
            continue
        text = sentence
        if level:
            tail = r'\blevel\s+' + re.escape(level) + r'\b(?:\s+benchmark)?'
            if title:
                text = re.sub(r'(?i)\b' + re.escape(title) + r'\b\s*[•·|\-]?\s*' + tail, ' ', text)
            text = re.sub(r'(?i)' + tail, ' ', text)
        text = re.sub(r'\s+', ' ', text).strip()
        text = re.sub(r'^[a-z]{1,2}\s+(?=[A-Z])', '', text)
        if words(text):
            result.append(text)
    return result


def clean_page_text(text, title='', level=''):
    """Drop credits, footers and title lines from raw page text (used when no clean sentences exist)."""
    title_c = _compact(title)
    keep = []
    for line in re.split(r'[\r\n]+', text or ''):
        low = line.lower()
        tokens = words(line)
        if not tokens or any(p in low for p in BOILER_PHRASES):
            continue
        if 'level' in tokens:
            continue
        compact = ''.join(tokens)
        if title_c and (compact == title_c or (len(compact) >= 6 and (compact in title_c or title_c in compact))):
            continue
        if all(t in BOILER_WORDS or len(t) == 1 or t == (level or '').lower() for t in tokens):
            continue
        keep.append(line.strip())
    return ' '.join(keep)


def _similar(a, b):
    if a == b:
        return 1.0
    if min(len(a), len(b)) < 3:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


def _close(a, b):
    s = _similar(a, b)
    return s >= 0.75 or (min(len(a), len(b)) >= 5 and s >= 0.66)


def align_words(ref, hyp):
    """Local alignment of reference words to heard words. Returns {ref_index: hyp_index} for matches."""
    if not ref or not hyp:
        return {}
    cache = {}

    def near(a, b):
        key = (a, b)
        if key not in cache:
            cache[key] = 2 if a == b else 1 if _close(a, b) else 0
        return cache[key]

    rows, cols = len(ref), len(hyp)
    score = [[0.0] * (cols + 1) for _ in range(rows + 1)]
    move = [[0] * (cols + 1) for _ in range(rows + 1)]
    best, best_at = 0.0, (0, 0)
    for i in range(1, rows + 1):
        a = ref[i - 1]
        prev, cur, mv = score[i - 1], score[i], move[i]
        for j in range(1, cols + 1):
            kind = near(a, hyp[j - 1])
            diag = prev[j - 1] + (2.0 if kind == 2 else 1.2 if kind == 1 else -1.0)
            up = prev[j] - 1.0          # page word not heard
            left = cur[j - 1] - 0.35    # extra narration not printed in the book
            value, step = 0.0, 0
            if diag > value:
                value, step = diag, 1
            if up > value:
                value, step = up, 2
            if left > value:
                value, step = left, 3
            cur[j] = value
            mv[j] = step
            if value > best:
                best, best_at = value, (i, j)
    matched = {}
    i, j = best_at
    while i > 0 and j > 0 and move[i][j]:
        step = move[i][j]
        if step == 1:
            if near(ref[i - 1], hyp[j - 1]):
                matched[i - 1] = j - 1
            i, j = i - 1, j - 1
        elif step == 2:
            i -= 1
        else:
            j -= 1
    return matched


def page_anchors(pages, matched, word_times, word_segment):
    """Per page: (first_time, last_time, first_segment, last_segment) of matched words, or None."""
    anchors = []
    offset = 0
    for page_words in pages:
        idx = [k for k in range(offset, offset + len(page_words)) if k in matched]
        content_hits = [k for k in idx if page_words[k - offset] not in STOP]
        enough = content_hits or len(idx) >= max(1, math.ceil(len(page_words) * 0.5))
        if idx and enough:
            first, last = matched[idx[0]], matched[idx[-1]]
            anchors.append((word_times[first][0], word_times[last][1], word_segment[first], word_segment[last]))
        else:
            anchors.append(None)
        offset += len(page_words)
    last = -1.0
    for k, anchor in enumerate(anchors):
        if anchor is None:
            continue
        if anchor[0] < last - 0.5:
            anchors[k] = None
        else:
            last = anchor[0]
    return anchors


def page_windows(anchors, duration, before=1.2, after=2.0):
    windows = []
    for k, anchor in enumerate(anchors):
        if anchor is not None:
            windows.append((max(0.0, anchor[0] - before), min(duration, anchor[1] + after)))
            continue
        prev = next((anchors[i] for i in range(k - 1, -1, -1) if anchors[i] is not None), None)
        nxt = next((anchors[i] for i in range(k + 1, len(anchors)) if anchors[i] is not None), None)
        lo = prev[1] - 0.5 if prev else 0.0
        hi = nxt[0] + 0.5 if nxt else duration
        windows.append((max(0.0, lo), min(duration, max(hi, lo + 1.0))))
    return windows


def viterbi_star(emission, pages_tokens, windows, blank=0, star_penalty=1.0, with_score=False):
    """CTC Viterbi over: star page1 star page2 ... star. Returns [(first_frame, last_frame)] per page or None."""
    import numpy as np
    T = emission.shape[0]
    kinds, tokens, page_of = [], [], []

    def add(kind, token, page):
        kinds.append(kind)
        tokens.append(token)
        page_of.append(page)

    add('star', 0, -1)
    first_tok, last_tok = [], []
    for k, toks in enumerate(pages_tokens):
        add('blank', blank, k)
        for index, token in enumerate(toks):
            add('tok', token, k)
            if index == 0:
                first_tok.append(len(kinds) - 1)
            if index == len(toks) - 1:
                last_tok.append(len(kinds) - 1)
            add('blank', blank, k)
        add('star', 0, -1)
    S = len(kinds)
    if T < S // 2:
        return (None, None) if with_score else None
    tok = np.array(tokens)
    star = np.array([k == 'star' for k in kinds])
    skip = np.zeros(S, dtype=bool)
    for s in range(2, S):
        if kinds[s] == 'tok' and not (kinds[s - 2] == 'tok' and tokens[s - 2] == tokens[s]):
            skip[s] = True
        elif kinds[s] == 'star' and kinds[s - 2] == 'tok':
            skip[s] = True
    lo = np.zeros(S, dtype=np.int64)
    hi = np.full(S, T - 1, dtype=np.int64)
    for s, page in enumerate(page_of):
        if page >= 0:
            lo[s], hi[s] = windows[page]
    star_em = emission.max(axis=1) - star_penalty
    NEG = np.float32(-1e9)
    columns = np.arange(S)

    dp = np.full(S, NEG, dtype=np.float32)
    e0 = emission[0, tok].astype(np.float32)
    e0[star] = star_em[0]
    e0[(0 < lo) | (0 > hi)] = NEG
    dp[:3] = e0[:3]
    back = np.zeros((T, S), dtype=np.int8)
    for t in range(1, T):
        e = emission[t, tok].astype(np.float32)
        e[star] = star_em[t]
        e[(t < lo) | (t > hi)] = NEG
        prev1 = np.empty_like(dp)
        prev1[0] = NEG
        prev1[1:] = dp[:-1]
        prev2 = np.full_like(dp, NEG)
        prev2[2:] = dp[:-2]
        prev2[~skip] = NEG
        stacked = np.stack([dp, prev1, prev2])
        choice = stacked.argmax(axis=0)
        dp = stacked[choice, columns] + e
        back[t] = choice
    end = max(range(S - 3, S), key=lambda s: dp[s])
    if dp[end] < -1e8:
        return (None, None) if with_score else None
    if with_score and not pages_tokens[0:1]:
        return [], float(dp[end])
    path = np.empty(T, dtype=np.int64)
    s = end
    for t in range(T - 1, -1, -1):
        path[t] = s
        s -= int(back[t, s])
    spans = []
    for k in range(len(pages_tokens)):
        frames_first = np.nonzero(path == first_tok[k])[0]
        frames_last = np.nonzero(path == last_tok[k])[0]
        spans.append((int(frames_first[0]), int(frames_last[-1])) if len(frames_first) and len(frames_last) else None)
    return (spans, float(dp[end])) if with_score else spans


def _wav_clip(pcm, start, end, folder, rate=16000, name='clip.wav'):
    import numpy as np
    import wave
    path = Path(folder) / name
    a = max(0, min(len(pcm) - 1, int(max(0.0, start) * rate)))
    b = max(a + 1, min(len(pcm), int(max(start + 0.3, end) * rate)))
    pcm16 = (np.clip(pcm[a:b], -1.0, 1.0) * 32767.0).astype('<i2')
    with wave.open(str(path), 'wb') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(pcm16.tobytes())
    return path


SOUND_TAGS = frozenset('music sound sounds cheering applause laughing laughter squeaking squeak barking bark '
                       'meowing chirping buzzing singing whistling bell bells ringing noise'.split())
OUTRO_WORDS = frozenset('connections connection'.split())


def _phonetic(word):
    s = re.sub(r'[^a-z]', '', word.lower())
    if len(s) <= 1:
        return s
    s = re.sub(r'^(kn|gn)', 'n', s)
    s = re.sub(r'^wr', 'r', s)
    s = re.sub(r'^wh', 'w', s)
    s = s.replace('pb', 'b').replace('ph', 'f').replace('tch', 'j').replace('dge', 'j').replace('dg', 'j')
    s = s.replace('ch', 'j').replace('sh', 'x').replace('ck', 'k').replace('qu', 'kw').replace('gh', '')
    s = re.sub(r'c(?=[eiy])', 's', s).replace('c', 'k')
    if len(s) >= 4 and s.endswith('e') and s[-2] not in 'aeiouy':
        s = s[:-1]
    elif len(s) >= 5 and s.endswith('es') and s[-3] not in 'aeiouysxj':
        s = s[:-2] + 's'
    elif len(s) >= 5 and s.endswith('ed') and s[-3] not in 'aeiouydt':
        s = s[:-2] + 'd'
    s = re.sub(r'[aeiouy]+', 'a', s)
    return re.sub(r'(.)\1+', r'\1', s)


def says_page(target, heard):
    """True when a clip transcript contains the page text and not much else."""
    keep = set(target or ())
    if any(w in OUTRO_WORDS and w not in keep for w in (heard or ())):
        return False
    heard = [w for w in heard or [] if w not in SOUND_TAGS or w in keep]
    if not heard or not target:
        return False
    if len(heard) > len(target) + max(1, math.ceil(len(target) * 0.25)):
        return False
    content = [w for w in target if w not in STOP] or target
    joined = ''.join(heard)
    hit = sum(1 for w in content if (len(w) >= 4 and w in joined) or any(_close(w, h) for h in heard))
    if hit >= max(1, math.ceil(len(content) * 0.6)):
        return True
    # Homophones and tiny recognition slips (bat/that, ant/and, cupboard/covered, ticket/take it).
    def slip(w, h):
        sim = _similar(w, h) if min(len(w), len(h)) >= 3 else float(w == h)
        if sim < 0.55 or (_phonetic(w)[-1:] not in ('', 'a') and _phonetic(h)[-1:] == 'a'):
            return False
        return not (len(content) == 1 and len(w) <= 3 and w[0] != h[0] and not h.startswith('th'))

    whole = SequenceMatcher(None, ''.join(target), joined).ratio()
    if whole >= 0.8 and all(any(slip(w, h) for h in heard) for w in content):
        return True
    p_target = [_phonetic(w) for w in target]
    p_heard = [_phonetic(w) for w in heard]
    p_joined = ''.join(p_heard)
    if SequenceMatcher(None, ''.join(p_target), p_joined).ratio() >= 0.84:
        return all((len(p) >= 4 and p in p_joined) or any(_similar(p, h) >= 0.82 for h in p_heard)
                   for p in (_phonetic(w) for w in content))
    return False


def _snap_start(start, starts, floor):
    onset = max((s for s in starts if start - 0.35 <= s <= start + 0.05), default=None)
    return max(floor, onset if onset is not None else start - 0.12)


def _snap_end(end, speech_ends):
    tail = min((e for e in speech_ends if end - 0.1 <= e <= end + 0.55), default=None)
    return tail + 0.18 if tail is not None else end + 0.28


def relax_span(pcm, start, end, floor, ceiling, rate=16000):
    """Expand a [start, end] span across consonant onset/release energy without crossing silence into neighbours."""
    import numpy as np
    n = len(pcm)
    if not n:
        return round(start, 3), round(end, 3)
    duration = n / rate
    lo_bound = max(0.0, floor + 0.04)
    hi_bound = min(duration, ceiling - 0.12)
    if hi_bound <= lo_bound + 0.25:
        return round(max(0.0, start), 3), round(min(duration, max(start + 0.25, end)), 3)
    step = int(0.02 * rate)
    w_lo = max(0, int(max(lo_bound, start - 0.4) * rate))
    w_hi = min(n, int(min(hi_bound, end + 0.7) * rate))
    win_rms = [float(np.sqrt(np.mean(pcm[k:k + step] ** 2))) for k in range(w_lo, max(w_lo + 1, w_hi - step), step)]
    noise = float(np.percentile(win_rms, 15)) if win_rms else 0.0
    thresh = max(0.0032, min(0.025, noise * 2.2))

    def rms_at(t):
        a = max(0, min(n, int(t * rate)))
        b = max(a, min(n, a + step))
        return float(np.sqrt(np.mean(pcm[a:b] ** 2))) if b > a else 0.0

    cur_s = max(lo_bound, min(start, hi_bound - 0.2))
    speech_s, quiet_run, t = cur_s, 0, cur_s - 0.02
    while t >= max(lo_bound, start - 0.28):
        if rms_at(t) >= thresh:
            speech_s, quiet_run = t, 0
        else:
            quiet_run += 1
            if quiet_run >= 3:
                break
        t -= 0.02
    new_start = max(lo_bound, speech_s - 0.08)

    cur_e = min(hi_bound, max(end, new_start + 0.2))
    speech_e, quiet_run, t = cur_e, 0, cur_e
    while t <= min(hi_bound - 0.02, end + 0.32):
        if rms_at(t) >= thresh:
            speech_e, quiet_run = t + 0.02, 0
        else:
            quiet_run += 1
            if quiet_run >= 7:
                break
        t += 0.02
    new_end = min(hi_bound, max(end, speech_e + 0.16))
    return round(new_start, 3), round(new_end, 3)


def secondary_model(model):
    """Another installed Whisper model used as a second opinion when verifying clips."""
    model = Path(model)
    folders = {model.parent, Path.home() / '.openstoryreader' / 'models'}
    found = [p for folder in folders if folder.is_dir() for p in sorted(folder.glob('ggml-*.bin'))
             if p.resolve() != model.resolve() and not p.is_symlink()]
    found.sort(key=lambda p: ('base' not in p.name, 'small' not in p.name, p.name))
    return found[0] if found else None


def align_anchored(texts, audio_path, model, device, transcribe, progress=lambda m: None,
                   intro='', star_penalty=1.0, second_model=None):
    """texts: [(route, text, source, has_story)]. Returns rows with candidateSeconds/endSeconds/verified."""
    from .ctc_align import _decode_audio_and_starts, _infer_emission, _load_session, normalize_for_ctc
    from .segment_align import hear_segments, speech_segments
    story = [(i, words(text), text) for i, (_, text, _, has_story) in enumerate(texts) if has_story and words(text)]
    if not story:
        return None
    segments, duration = speech_segments(audio_path)
    if not segments or duration > MAX_SECONDS:
        return None
    sess, vocab = _load_session()
    audio, starts = _decode_audio_and_starts(audio_path)
    progress('分段转写朗读，建立锚点')
    heard = hear_segments(audio_path, segments, model, device, transcribe, progress)
    hyp, word_times, word_segment = [], [], []
    for index, ((seg_start, seg_end), seg_words) in enumerate(zip(segments, heard)):
        n = len(seg_words)
        for k, w in enumerate(seg_words):
            hyp.append(w)
            word_times.append((seg_start + (seg_end - seg_start) * k / n,
                               seg_start + (seg_end - seg_start) * (k + 1) / n))
            word_segment.append(index)
    pages = [w for _, w, _ in story]
    matched = align_words([w for page in pages for w in page], hyp)
    anchors = page_anchors(pages, matched, word_times, word_segment)
    windows = page_windows(anchors, duration)

    progress('强制对齐各页（含旁白吸收）')
    emission = _infer_emission(sess, audio)
    T = emission.shape[0]
    fps = T / duration
    blank = vocab.get('<pad>', 0)
    page_tokens = [normalize_for_ctc(text, vocab) for _, _, text in story]
    usable = [k for k, toks in enumerate(page_tokens) if toks]
    seq = [page_tokens[k] for k in usable]
    wins = [windows[k] for k in usable]
    intro_tokens = normalize_for_ctc(intro, vocab) if intro else []
    if intro_tokens and wins:
        seq = [intro_tokens] + seq
        wins = [(0.0, max(1.0, wins[0][1]))] + wins
    frame_windows = [(int(a * fps), min(T - 1, int(math.ceil(b * fps)))) for a, b in wins]
    spans = viterbi_star(emission, seq, frame_windows, blank=blank, star_penalty=star_penalty)
    if spans is None:
        spans = viterbi_star(emission, seq, [(0, T - 1)] * len(seq), blank=blank, star_penalty=star_penalty)
    if spans is None:
        return None
    if intro_tokens and wins:
        spans = spans[1:]
    placed = {k: (span[0] / fps, (span[1] + 1) / fps) for k, span in zip(usable, spans) if span is not None}
    speech_ends = [e for _, e in segments]

    def refine(raw_start, raw_end, floor, ceiling):
        start = _snap_start(raw_start, starts, floor)
        end = min(_snap_end(raw_end, speech_ends), ceiling - 0.05, duration)
        return relax_span(audio, start, end, floor, ceiling)

    with tempfile.TemporaryDirectory() as folder:
        def check(k, start, end):
            clip = _wav_clip(audio, start, end, folder)
            said = ''
            for listener in (model, second_model):
                if listener is None or not clip.is_file():
                    continue
                try:
                    spoken = transcribe(clip, Path(listener), device)[0]
                except ValueError:
                    spoken = []
                said = said or ' '.join(spoken)
                if says_page(story[k][1], spoken):
                    return True, ' '.join(spoken)
            return False, said

        seg_gaps = [(segments[i][0] - segments[i - 1][1], segments[i][0], segments[i - 1][1])
                    for i in range(1, len(segments)) if segments[i][0] - segments[i - 1][1] >= 0.35]

        def build_candidates(k, start, end, floor, ceiling):
            cands = [(start, end)]
            internal_after = sorted(((gap, s) for gap, s, _ in seg_gaps if start + 0.5 <= s <= end - 0.45),
                                    reverse=True)
            for _, s in internal_after[:2]:
                cands.append((max(floor, s - 0.08), end))
            internal_before = sorted(((gap, e) for gap, _, e in seg_gaps if start + 0.45 <= e <= end - 0.5),
                                     reverse=True)
            for _, e in internal_before[:1]:
                cands.append((start, min(e + 0.12, ceiling - 0.05, duration)))
            anchor = anchors[k]
            if anchor is not None:
                seg_start = segments[anchor[2]][0]
                seg_end = segments[anchor[3]][1] + 0.15
                if abs(seg_start - start) > 0.4 or abs(seg_end - end) > 0.6:
                    cands.append((max(floor, seg_start), min(seg_end, ceiling - 0.05, duration)))
            for seg_s, seg_e in segments:
                if max(floor, end - 0.25) <= seg_s <= ceiling - 0.6:
                    cands.append((max(floor, seg_s - 0.08), min(seg_e + 0.15, ceiling - 0.05, duration)))
                    if len(cands) >= 6:
                        break
            seen, unique = set(), []
            for a_t, b_t in cands:
                key = (round(a_t, 2), round(b_t, 2))
                if b_t - a_t >= 0.3 and key not in seen:
                    seen.add(key)
                    unique.append((a_t, b_t))
            return unique

        order = sorted(placed)
        result = {}
        previous_end = 0.0
        for position, k in enumerate(order):
            raw_start, raw_end = placed[k]
            nxt = placed[order[position + 1]][0] if position + 1 < len(order) else duration
            start, end = refine(raw_start, raw_end, previous_end, nxt)
            candidates = build_candidates(k, start, end, previous_end, nxt)
            chosen, ok, said = None, False, ''
            for cand_start, cand_end in candidates:
                progress(f'逐页回听校验 {position + 1} / {len(order)}')
                passed, heard_text = check(k, cand_start, cand_end)
                if chosen is None:
                    chosen, said = (cand_start, cand_end), heard_text
                if passed:
                    chosen, ok, said = (cand_start, cand_end), True, heard_text
                    break
            if chosen is None:
                continue
            previous_end = chosen[1]
            result[k] = [chosen[0], chosen[1], ok, said]

        # Second pass: re-align runs of unverified pages between verified neighbours.
        ordered = [k for k in usable]
        position = 0
        while position < len(ordered):
            k = ordered[position]
            if k in result and result[k][2]:
                position += 1
                continue
            run_end = position
            while run_end < len(ordered) and not (ordered[run_end] in result and result[ordered[run_end]][2]):
                run_end += 1
            run = ordered[position:run_end]
            left = next((result[ordered[i]][1] for i in range(position - 1, -1, -1)
                         if ordered[i] in result and result[ordered[i]][2]), 0.0)
            right = result[ordered[run_end]][0] if run_end < len(ordered) else duration
            a, b = int(left * fps), min(T, int(math.ceil(right * fps)))
            if b - a > 4 * len(run):
                piece = emission[a:b]
                again = viterbi_star(piece, [page_tokens[j] for j in run], [(0, b - a - 1)] * len(run),
                                     blank=blank, star_penalty=star_penalty)
                floor = left
                for j, span in zip(run, again or []):
                    if span is None:
                        continue
                    later = [result[o][0] for o in ordered if o in result and result[o][2] and result[o][0] > floor]
                    ceiling = min(later + [right])
                    start, end = refine(a / fps + span[0] / fps, a / fps + (span[1] + 1) / fps, floor, ceiling)
                    for cand_start, cand_end in build_candidates(j, start, end, floor, ceiling):
                        progress('复核未通过页，二次对齐')
                        passed, heard_text = check(j, cand_start, cand_end)
                        if passed:
                            result[j] = [cand_start, cand_end, True, heard_text]
                            floor = cand_end
                            break
            position = run_end

    rows = []
    last = -1.0
    by_index = {story[k][0]: v for k, v in result.items()}
    for i, (route, text, source, _) in enumerate(texts):
        item = by_index.get(i)
        if item is not None and item[0] <= last:
            item = None
        if item is not None:
            last = item[0]
        rows.append(dict(route=route, textSource=source, opening=' '.join(words(text)[:12]),
                         candidateSeconds=round(item[0], 3) if item else None,
                         endSeconds=round(item[1], 3) if item else None,
                         verified=bool(item and item[2]),
                         transcriptContext=item[3] if item else '', status='pending', seconds=None))
    return rows
