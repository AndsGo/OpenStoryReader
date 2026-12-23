"""Local English speech synthesis: Kokoro-82M ONNX (when installed) with eSpeak NG fallback."""
import ctypes as c
from functools import lru_cache
import hashlib
import importlib.util
from io import BytesIO
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
import wave

_lock = Lock()

TTS_DIR = Path.home() / '.openstoryreader' / 'tts'
TTS_CACHE_DIR = Path.home() / '.openstoryreader' / 'tts-cache'

KOKORO_VOICES = {
    'af_heart': ('en-us', 'US Female · Heart（温暖绘本女声 · 推荐）'),
    'af_bella': ('en-us', 'US Female · Bella（明亮亲和女声）'),
    'af_sky': ('en-us', 'US Female · Sky（清脆活泼女声）'),
    'am_michael': ('en-us', 'US Male · Michael（自然美式男声）'),
    'am_adam': ('en-us', 'US Male · Adam（沉稳播音男声）'),
    'bf_emma': ('en-gb', 'UK Female · Emma（温润标准英音）'),
    'bf_lily': ('en-gb', 'UK Female · Lily（优雅英伦故事女声）'),
    'bm_george': ('en-gb', 'UK Male · George（英伦故事男声）'),
}


def kokoro_installed_pkg():
    return importlib.util.find_spec('kokoro_onnx') is not None


def kokoro_model_ready(tts_dir=TTS_DIR):
    model = tts_dir / 'kokoro-v1.0.int8.onnx'
    voices = tts_dir / 'voices-v1.0.bin'
    return (
        model.is_file() and not model.is_symlink()
        and voices.is_file() and not voices.is_symlink()
    )


def kokoro_available(tts_dir=TTS_DIR):
    return kokoro_installed_pkg() and kokoro_model_ready(tts_dir)


@lru_cache(maxsize=1)
def _kokoro_engine(tts_dir_str):
    from kokoro_onnx import Kokoro
    d = Path(tts_dir_str)
    return Kokoro(str(d / 'kokoro-v1.0.int8.onnx'), str(d / 'voices-v1.0.bin'))


@lru_cache(maxsize=1)
def synth():
    import espeakng_loader
    lib = espeakng_loader.load_library()
    lib.espeak_Info.restype = c.c_char_p
    if lib.espeak_Info(None) != b'1.52.0':
        raise ValueError('Expected eSpeak NG 1.52.0')
    rate = lib.espeak_Initialize(2, 0, espeakng_loader.get_data_path().encode(), 0)
    if rate != 22050 or lib.espeak_SetVoiceByName(b'en-us'):
        raise ValueError('Cannot initialize en-us')
    chunks = []

    @c.CFUNCTYPE(c.c_int, c.c_void_p, c.c_int, c.c_void_p)
    def capture(samples, count, events):
        if samples:
            chunks.append(c.string_at(samples, 2 * count))
        return 0

    def say(text):
        lib.espeak_SetSynthCallback(capture)
        chunks.clear()
        raw = text.encode()
        if lib.espeak_Synth(raw, len(raw) + 1, 0, 1, 0, 4097, None, None):
            raise ValueError('Synthesis failed')
        return b''.join(chunks)

    return say


def _kokoro_wav(text, voice, tts_dir):
    import numpy as np
    lang, _ = KOKORO_VOICES.get(voice, ('en-us', ''))
    engine = _kokoro_engine(str(tts_dir))
    samples, sample_rate = engine.create(text, voice=voice, speed=1.0, lang=lang)
    pcm = (np.clip(samples, -1.0, 1.0) * 32767.0).astype('<i2').tobytes()
    output = BytesIO()
    with wave.open(output, 'wb') as wav:
        wav.setparams((1, 2, int(sample_rate), 0, 'NONE', ''))
        wav.writeframes(pcm)
    return output.getvalue()


def pronounce(word, voice='af_heart', tts_dir=TTS_DIR, cache_dir=TTS_CACHE_DIR):
    text = (word or '').strip()
    if voice not in KOKORO_VOICES:
        voice = 'af_heart'
    if text and kokoro_available(tts_dir):
        key = hashlib.sha256(f'kokoro-v1:{voice}:{text}'.encode('utf-8')).hexdigest()[:24]
        cached = cache_dir / f'{key}.wav'
        try:
            if cached.is_file() and not cached.is_symlink():
                return cached.read_bytes()
        except OSError:
            pass
        try:
            with _lock:
                wav_bytes = _kokoro_wav(text, voice, tts_dir)
            if len(text) <= 300:
                try:
                    cache_dir.mkdir(parents=True, exist_ok=True)
                    with NamedTemporaryFile(dir=cache_dir, delete=False) as tmp:
                        tmp.write(wav_bytes)
                        tmp_path = Path(tmp.name)
                    try:
                        os.link(tmp_path, cached)
                    except OSError:
                        pass
                    finally:
                        tmp_path.unlink(missing_ok=True)
                except OSError:
                    pass
            return wav_bytes
        except Exception:
            pass

    with _lock:
        samples = synth()(text or word)
    output = BytesIO()
    with wave.open(output, 'wb') as wav:
        wav.setparams((1, 2, 22050, 0, 'NONE', ''))
        wav.writeframes(samples)
    return output.getvalue()
