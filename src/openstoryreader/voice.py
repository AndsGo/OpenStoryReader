"""Local English word audio, serialized because eSpeak uses global state."""
import ctypes as c
from functools import lru_cache
from io import BytesIO
from threading import Lock
import wave

_lock = Lock()


@lru_cache(maxsize=1)
def synth():
    import espeakng_loader
    lib = espeakng_loader.load_library()
    lib.espeak_Info.restype = c.c_char_p
    if lib.espeak_Info(None) != b'1.52.0':
        raise ValueError('Expected eSpeak NG 1.52.0')
    rate = lib.espeak_Initialize(2,0,espeakng_loader.get_data_path().encode(),0)
    if rate != 22050 or lib.espeak_SetVoiceByName(b'en-us'):
        raise ValueError('Cannot initialize en-us')
    chunks = []

    @c.CFUNCTYPE(c.c_int,c.c_void_p,c.c_int,c.c_void_p)
    def capture(samples,count,events):
        if samples:
            chunks.append(c.string_at(samples,2*count))
        return 0

    def say(text):
        lib.espeak_SetSynthCallback(capture)
        chunks.clear()
        raw = text.encode()
        if lib.espeak_Synth(raw,len(raw)+1,0,1,0,4097,None,None):
            raise ValueError('Synthesis failed')
        return b''.join(chunks)
    return say


def pronounce(word):
    with _lock:
        samples = synth()(word)
    output = BytesIO()
    with wave.open(output, 'wb') as wav:
        wav.setparams((1, 2, 22050, 0, 'NONE', ''))
        wav.writeframes(samples)
    return output.getvalue()
