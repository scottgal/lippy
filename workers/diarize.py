"""Cluster voices within one isolated mono trial. No voiceprints are persisted."""
import json
from pathlib import Path
import sys
import wave

import numpy as np
import sherpa_onnx as so

models = Path(__file__).resolve().parents[1] / "models"
segmentation = models / "sherpa-onnx-pyannote-segmentation-3-0" / "model.onnx"
embedding = models / "wespeaker.onnx"

def turns(path, count):
    with wave.open(path) as wav:
        if (wav.getnchannels(), wav.getframerate(), wav.getsampwidth()) != (1, 16000, 2):
            raise ValueError("Expected mono 16 kHz signed 16-bit PCM")
        audio = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype("float32") / 32768
    if not audio.any():
        return []
    for file in (segmentation, embedding):
        if not file.is_file():
            raise FileNotFoundError(f"Missing {file.name}. Run bash scripts/speakers.sh")
    config = so.OfflineSpeakerDiarizationConfig(
        segmentation=so.OfflineSpeakerSegmentationModelConfig(
            pyannote=so.OfflineSpeakerSegmentationPyannoteModelConfig(model=str(segmentation)),
            num_threads=3),
        embedding=so.SpeakerEmbeddingExtractorConfig(model=str(embedding), num_threads=2),
        clustering=so.FastClusteringConfig(num_clusters=count or -1, threshold=0.5),
        min_duration_on=0.25, min_duration_off=0.25)
    if not config.validate():
        raise ValueError("Invalid diarization configuration")
    engine = so.OfflineSpeakerDiarization(config)
    result = engine.process(audio).sort_by_start_time()
    return [dict(Start=round(t.start,3), End=round(t.end,3), Speaker=t.speaker) for t in result]

if __name__ == "__main__":
    print(json.dumps(turns(sys.argv[1],int(sys.argv[2]))))
