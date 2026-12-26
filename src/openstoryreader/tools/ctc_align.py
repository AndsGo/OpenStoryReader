"""High-precision English CTC forced alignment using wav2vec2 ONNX."""
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import threading

_SESSION_LOCK = threading.Lock()
_CACHED = None

_ONES = (
    'ZERO', 'ONE', 'TWO', 'THREE', 'FOUR', 'FIVE', 'SIX', 'SEVEN', 'EIGHT', 'NINE',
    'TEN', 'ELEVEN', 'TWELVE', 'THIRTEEN', 'FOURTEEN', 'FIFTEEN', 'SIXTEEN',
    'SEVENTEEN', 'EIGHTEEN', 'NINETEEN',
)
_TENS = ('', '', 'TWENTY', 'THIRTY', 'FORTY', 'FIFTY', 'SIXTY', 'SEVENTY', 'EIGHTY', 'NINETY')
_BOILERPLATE = frozenset({
    'leveled', 'book', 'learning', 'correlation', 'fountas', 'pinnell',
    'reading', 'recovery', 'dra', 'all', 'rights', 'reserved', 'word', 'count',
    'visit', 'thousands', 'books', 'materials', 'level',
})


def ctc_dir(home=None):
    base = Path(home) if home is not None else Path.home() / '.openstoryreader'
    return base / 'align'


def ctc_pkg_available():
    return (
        importlib.util.find_spec('onnxruntime') is not None
        and importlib.util.find_spec('numpy') is not None
    )


def ctc_model_ready(home=None):
    folder = ctc_dir(home)
    return (folder / 'model_int8.onnx').is_file() and (folder / 'vocab.json').is_file()


def ctc_available(home=None):
    return ctc_pkg_available() and ctc_model_ready(home)


def _num_to_words(match):
    n = int(match.group(0))
    if n < 20:
        return _ONES[n]
    if n < 100:
        tens, ones = divmod(n, 10)
        return _TENS[tens] if not ones else f'{_TENS[tens]} {_ONES[ones]}'
    return match.group(0)


def normalize_for_ctc(text, vocab):
    text = re.sub(r'\b\d{1,2}\b', _num_to_words, text.replace('’', "'"))
    cleaned = re.sub(r"[^A-Za-z' ]+", ' ', text).upper().strip()
    cleaned = re.sub(r'\s+', ' ', cleaned)
    ids = []
    for ch in cleaned:
        tok = '|' if ch == ' ' else ch
        if tok in vocab:
            ids.append(vocab[tok])
    return ids


def _intro_text(book, pre_texts):
    if not pre_texts:
        return ''
    # Prefer the shortest pre-story page with author/illustrator credits (avoids layered cover duplicates)
    candidates = [t for t in pre_texts if 'written by' in t.lower() or 'illustrated by' in t.lower()]
    if not candidates:
        return ''
    chosen = min(candidates, key=len)
    cleaned = re.sub(r'https?://\S+|www\.\S+', ' ', chosen, flags=re.I)
    tokens = []
    for word in re.findall(r"[A-Za-z']+", cleaned):
        low = word.lower()
        if low in _BOILERPLATE:
            continue
        if len(low) <= 2 and low == (book.get('level') or '').lower():
            continue
        tokens.append(word)
    # Remove duplicate adjacent words or repeated 3-word phrases caused by layered PDF text
    dedup = []
    seen_trigrams = set()
    i = 0
    while i < len(tokens):
        if dedup and tokens[i].lower() == dedup[-1].lower():
            i += 1
            continue
        if i + 2 < len(tokens):
            tri = tuple(w.lower() for w in tokens[i:i + 3])
            if tri in seen_trigrams:
                i += 3
                continue
            seen_trigrams.add(tri)
        dedup.append(tokens[i])
        i += 1
    return ' '.join(dedup[:24])


def _load_session(home=None):
    global _CACHED
    folder = ctc_dir(home)
    model_path = folder / 'model_int8.onnx'
    vocab_path = folder / 'vocab.json'
    key = (str(model_path), model_path.stat().st_mtime_ns)
    with _SESSION_LOCK:
        if _CACHED and _CACHED[0] == key:
            return _CACHED[1], _CACHED[2]
        import onnxruntime as ort
        vocab = json.loads(vocab_path.read_text(encoding='utf-8'))
        opts = ort.SessionOptions()
        threads = os.getenv('OSR_CTC_THREADS')
        if threads and threads.isdigit():
            opts.intra_op_num_threads = int(threads)
        sess = ort.InferenceSession(str(model_path), sess_options=opts, providers=['CPUExecutionProvider'])
        _CACHED = (key, sess, vocab)
        return sess, vocab


def _decode_audio_and_starts(audio_path):
    import numpy as np
    pcm = subprocess.check_output([
        'ffmpeg', '-nostdin', '-hide_banner', '-loglevel', 'error',
        '-protocol_whitelist', 'file', '-i', str(Path(audio_path).resolve()),
        '-ac', '1', '-ar', '16000', '-f', 'f32le', 'pipe:1',
    ], timeout=120)
    audio = np.frombuffer(pcm, dtype=np.float32).copy()
    if not len(audio):
        raise ValueError('音频为空，无法对齐。')
    audio = (audio - audio.mean()) / np.sqrt(audio.var() + 1e-7)

    starts = []
    try:
        probe = subprocess.run([
            'ffmpeg', '-nostdin', '-hide_banner', '-nostats', '-loglevel', 'info',
            '-protocol_whitelist', 'file', '-i', str(Path(audio_path).resolve()),
            '-af', 'silencedetect=n=-42dB:d=0.32', '-f', 'null', '-',
        ], capture_output=True, timeout=60)
        starts = [float(t) for t in re.findall(rb'silence_end: ([0-9.]+)', probe.stderr or b'')]
    except (OSError, subprocess.SubprocessError):
        pass
    return audio, starts


def _log_softmax(logits):
    import numpy as np
    m = logits.max(axis=-1, keepdims=True)
    e = np.exp(logits - m)
    return (logits - m) - np.log(e.sum(axis=-1, keepdims=True))


def _ctc_viterbi(emission, tokens, blank_id=0):
    import numpy as np
    T = emission.shape[0]
    S = 2 * len(tokens) + 1
    if T < len(tokens):
        return [0] * len(tokens)
    ext = [blank_id] * S
    for i, t in enumerate(tokens):
        ext[2 * i + 1] = t

    neg_inf = -1e9
    dp = np.full(S, neg_inf, dtype=np.float32)
    dp[0] = emission[0, ext[0]]
    if S > 1:
        dp[1] = emission[0, ext[1]]
    back = np.zeros((T, S), dtype=np.int16)
    indices = np.arange(S, dtype=np.int16)

    for t in range(1, T):
        em = emission[t, ext]
        stay = dp
        prev1 = np.empty_like(dp)
        prev1[0] = neg_inf
        prev1[1:] = dp[:-1]
        prev2 = np.full_like(dp, neg_inf)
        for s in range(2, S):
            if ext[s] != blank_id and ext[s] != ext[s - 2]:
                prev2[s] = dp[s - 2]

        best_prev = stay.copy()
        choice = indices.copy()
        m1 = prev1 > best_prev
        best_prev[m1] = prev1[m1]
        choice[m1] = indices[m1] - 1
        m2 = prev2 > best_prev
        best_prev[m2] = prev2[m2]
        choice[m2] = indices[m2] - 2
        dp = best_prev + em
        back[t] = choice

    s = S - 1 if S == 1 or dp[S - 1] >= dp[S - 2] else S - 2
    path = [0] * T
    for t in range(T - 1, -1, -1):
        path[t] = s
        s = int(back[t, s])

    first_frame = {}
    for t, st in enumerate(path):
        if st % 2 == 1 and st not in first_frame:
            first_frame[st] = t
    return [first_frame.get(2 * i + 1, 0) for i in range(len(tokens))]


def _infer_emission(sess, audio):
    import numpy as np
    chunk = 60 * 16000
    if len(audio) <= 90 * 16000:
        logits = sess.run(None, {'input_values': audio[None, :]})[0][0]
        return _log_softmax(logits)
    parts = []
    for start in range(0, len(audio), chunk):
        seg = audio[start:start + chunk]
        if len(seg) < 1600:
            break
        parts.append(_log_softmax(sess.run(None, {'input_values': seg[None, :]})[0][0]))
    return np.concatenate(parts, axis=0)


def align_with_ctc(book, texts, audio_path, *, home=None):
    """Align extracted page texts to audio using wav2vec2 CTC forced alignment."""
    pre_texts = []
    story_pages = []
    seen_story = False
    for route, text, source, has_story in texts:
        if has_story:
            seen_story = True
            story_pages.append((route, text, source))
        elif not seen_story and text:
            pre_texts.append(text)

    if sum(len(t) for _, t, _ in story_pages) > 3000:
        return None

    sess, vocab = _load_session(home)
    audio, starts = _decode_audio_and_starts(audio_path)
    duration = len(audio) / 16000.0
    if duration > 240:
        return None
    emission = _infer_emission(sess, audio)
    T = emission.shape[0]

    all_tokens = []
    intro = _intro_text(book, pre_texts)
    if intro:
        intro_toks = normalize_for_ctc(intro, vocab)
        if intro_toks:
            all_tokens.extend(intro_toks)
            all_tokens.append(vocab['|'])

    page_offsets = {}
    for route, text, source in story_pages:
        toks = normalize_for_ctc(text, vocab)
        if toks:
            page_offsets[route] = len(all_tokens)
            all_tokens.extend(toks)
            all_tokens.append(vocab['|'])

    frames = _ctc_viterbi(emission, all_tokens, blank_id=vocab.get('<pad>', 0)) if all_tokens else []

    previous = -1.0
    rows = []
    for route, text, source, _ in texts:
        candidate = None
        if route in page_offsets and frames:
            raw = frames[page_offsets[route]] * duration / T
            onset = min(starts, key=lambda t: abs(raw - t), default=raw)
            time_val = onset if abs(raw - onset) <= 0.45 and onset > previous else raw
            if round(time_val, 3) > previous:
                candidate = previous = round(time_val, 3)
        opening = ' '.join(re.findall(r"[a-z]+(?:'[a-z]+)?", text.lower().replace('’', "'"))[:12])
        rows.append(dict(
            route=route,
            textSource=source,
            opening=opening,
            candidateSeconds=candidate,
            transcriptContext='CTC forced alignment' if candidate is not None else '',
            status='pending',
            seconds=None,
        ))
    return rows
