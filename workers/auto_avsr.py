"""Visual-only adapter for mpc001's Auto-AVSR Space. Supply a local checkout and weights."""
import contextlib
import os
from pathlib import Path
import sys

video = str(Path(sys.argv[1]).resolve())
root = Path(os.environ["AVSR_ROOT"]).resolve()
config = str(Path(os.environ["AVSR_CONFIG"]).resolve())
sys.path.insert(0, str(root))
os.chdir(root)
with contextlib.redirect_stdout(sys.stderr):
    from pipelines.pipeline import InferencePipeline
    recognizer = InferencePipeline(config, detector="mediapipe", face_track=True,
                                   device=os.environ.get("AVSR_DEVICE", "cuda:0"))
    if recognizer.modality != "video":
        raise ValueError("A video-only configuration is required")
    transcript = recognizer(video)
    if not isinstance(transcript, str):
        raise TypeError("Expected a transcript string")
print(transcript.strip())
