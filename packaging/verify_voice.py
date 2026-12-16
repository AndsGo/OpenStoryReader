"""Compare the Paper Harbour tracks against the built-in eSpeak NG English voice."""
import ctypes as c
from pathlib import Path
import json
import subprocess

from make_samples import BOOKS
import espeakng_loader
import numpy as np
from scipy.signal import correlate

dll = espeakng_loader.load_library()
dll.espeak_Info.restype = c.c_char_p
if dll.espeak_Info(None) != b'1.52.0':
    raise SystemExit('Expected eSpeak NG 1.52.0')
rate = dll.espeak_Initialize(2, 0, espeakng_loader.get_data_path().encode(), 0)
if rate != 22050 or dll.espeak_SetVoiceByName(b'en-us'):
    raise SystemExit('Cannot initialize en-us')
chunks = []


@c.CFUNCTYPE(c.c_int, c.c_void_p, c.c_int, c.c_void_p)
def collect(samples, count, events):
    if samples:
        chunks.append(c.string_at(samples, 2*count))
    return 0


dll.espeak_SetSynthCallback(collect)
texts = [lines[:3] for _, _, lines in BOOKS[:2]]
for index, lines in enumerate(texts, 1):
    folder = Path(__file__).resolve().parents[1]/'src/openstoryreader/examples/books'/f'DEMO-{index:04}'
    cues = json.loads((folder/'page-cues.json').read_bytes())['cues']
    pcm = subprocess.check_output(['ffmpeg','-v','error','-protocol_whitelist','file','-i',
                                   str(folder/'narration.mp3'),'-f','s16le','-'])
    track = np.frombuffer(pcm, '<i2').astype(float)
    for text, cue in zip(lines, cues.values(), strict=True):
        chunks.clear()
        raw = text.encode()
        if dll.espeak_Synth(raw, len(raw)+1, 0, 1, 0, 4097, None, None):
            raise SystemExit('Synthesis failed')
        clip = np.frombuffer(b''.join(chunks), '<i2').astype(float)
        start = correlate(track, clip, mode='valid').argmax()
        score = np.corrcoef(track[start:start+len(clip)], clip)[0,1]
        print(folder.name, text, round(start/rate, 4), round(score, 5))
        if not score >= .98 or abs(start/rate-cue) > .002:
            raise SystemExit('Check narration provenance or timing')
