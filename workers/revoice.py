"""Synthesize only supplied caption text. No recording or reference input."""
import ctypes as c
import json
from pathlib import Path
import re
import sys
import wave

import espeakng_loader
import numpy as np
from video_clock import FPS
import onnxruntime as ort

ROOT = Path(__file__).resolve().parents[1]
RATE = 24000


class Synth:
    def __init__(self, folder=ROOT / "models/voice"):
        self.lib = c.CDLL(espeakng_loader.get_library_path())
        self.lib.espeak_TextToPhonemes.argtypes = [c.POINTER(c.c_char_p), c.c_int, c.c_int]
        self.lib.espeak_TextToPhonemes.restype = c.c_char_p
        if self.lib.espeak_Initialize(2, 0, espeakng_loader.get_data_path().encode(), 0x8000) <= 0:
            raise RuntimeError("Cannot load pronunciation data")
        if self.lib.espeak_SetVoiceByName(b"en-us"):
            raise RuntimeError("English voice unavailable")
        options = ort.SessionOptions()
        options.intra_op_num_threads = 3
        self.session = ort.InferenceSession(str(next(folder.glob("*.onnx"))), options,
                                            providers=["CPUExecutionProvider"])
        self.tokens = {line[0]:int(line[2:]) for line in (folder/"tokens.txt").read_text().splitlines()}
        self.styles = np.fromfile(folder/"voices.bin", dtype="<f4").reshape(8,400,256)
        self.priors = list(map(float,self.session.get_modelmeta().custom_metadata_map["speaker_speed_priors"].split(",")))

    def speech(self, text, voice, speed=1.0):
        data = c.c_char_p(text.lower().encode())
        parts = []
        while data.value:
            parts.append(self.lib.espeak_TextToPhonemes(c.byref(data), 1, 2).decode())
        phones = " ".join(re.findall(r"\w+|[^\w\s]", " ".join(parts)))
        ids = [self.tokens[ch] for ch in phones if ch in self.tokens]
        if not ids or len(ids) > 395:
            return np.zeros(0, dtype=np.float32)
        inputs = dict(input_ids=np.array([[0,*ids,10,0]], dtype=np.int64),
                      style=self.styles[voice,min(len(text),399)][None],
                      speed=np.array([self.priors[voice]*speed], dtype=np.float32))
        audio = self.session.run(None, inputs)[0].reshape(-1)
        active = np.flatnonzero(abs(audio) > .008)
        return audio[max(0,active[0]-720):active[-1]+1200] if len(active) else audio[:0]


def fit(engine, text, voice, limit):
    import subprocess
    audio = engine.speech(text, voice)
    if len(audio) > limit:
        # Preserve pitch when fitting a fast phrase. Skip unintelligibly short slots.
        ratio = len(audio) / limit
        if ratio > 2.3:
            return b""
        result = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(RATE),
                                 "-i", "-", "-af", f"atempo={ratio:.5f}", "-f", "f32le", "-"],
                                input=audio.astype("<f4").tobytes(), capture_output=True, check=True)
        audio = np.frombuffer(result.stdout, "<f4")[:limit].copy()
    if len(audio) > 480:
        audio[-240:] *= np.linspace(1, 0, 240)
    return (np.clip(audio, -1, 1) * 30000).astype("<i2").tobytes()


def render(engine, spans, path):
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", ""))
        for item in spans:
            start = item["Start"] * (RATE // FPS)
            end = item["End"] * (RATE // FPS)
            if not out.tell() <= start < end or end-start > 12*RATE:
                raise ValueError("Invalid voice timing")
            audio = fit(engine, item["Text"], item["Voice"], end-start)
            if audio:
                while out.tell() < start:
                    out.writeframesraw(bytes(2*min(RATE, start-out.tell())))
                out.writeframesraw(audio)
        if not out.tell():
            raise ValueError("No speakable captions")


if __name__ == "__main__":
    render(Synth(), json.load(sys.stdin), sys.argv[1])
