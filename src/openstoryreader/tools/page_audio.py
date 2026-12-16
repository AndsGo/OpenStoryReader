"""Locate independently recorded page clips in a book's full narration."""
from pathlib import Path
import json
import subprocess

import numpy as np
from scipy.signal import correlate


def envelope(path):
    pcm = subprocess.check_output(['ffmpeg', '-nostdin', '-v', 'error', '-protocol_whitelist', 'file', '-i', str(path),
                                   '-ac', '1', '-ar', '8000', '-f', 'f32le', '-'])
    samples = np.frombuffer(pcm, dtype='<f4')
    return np.sqrt(np.mean(samples[:len(samples) // 80 * 80].reshape(-1, 80).astype(float)**2, axis=1))


def candidates(book, staged):
    manifest = json.loads((staged / 'page-audio.json').read_text(encoding='utf-8-sig'))
    routes = [route for route, _ in book['readingPages']]
    if not isinstance(manifest, dict) or not manifest.keys() <= set(routes):
        raise ValueError('Page clips must use valid reading-page routes')
    full = envelope(book['folder'] / book['audio'])
    energy = np.r_[0, np.cumsum(full**2)]
    rows = []
    previous = -1
    for route in routes:
        row = dict(route=route, status='pending', seconds=None, candidateSeconds=None)
        if route in manifest:
            clip = (staged / Path(manifest[route])).resolve()
            if not clip.is_relative_to(staged.resolve()):
                raise ValueError('Page clip lies outside the staged book')
            clip = envelope(clip)
            active = np.flatnonzero(clip > clip.max(initial=0) * .04)
            if active.size:
                template = clip[active[0]:active[-1] + 1]
                if len(template) <= len(full):
                    power = np.dot(template, template)
                    window = np.maximum(0, energy[len(template):] - energy[:-len(template)])
                    score = correlate(full, template, mode='valid', method='fft')
                    score /= np.sqrt(np.maximum(window * power, 1e-20))
                    score[window < power * .02] = -1
                    peak = int(score.argmax())
                    best = float(score[peak])
                    score[max(0, peak - 70):peak + 71] = -1
                    row['waveformSimilarity'] = round(best, 4)
                    if best >= .96 and best - score.max() >= .008 and peak > previous:
                        row['candidateSeconds'] = peak / 100
                        previous = peak
        rows.append(row)
    return rows
