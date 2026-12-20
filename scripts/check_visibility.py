"""Exercise the actual decoder on clear, covered and partially covered Roman footage."""
import subprocess
import sys
import tempfile
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "workers"))
from visual_review import Reader, adaptive, evidence


def check(reader, folder):
    source = ROOT / "data/samples/video/roman-000.mp4"
    mask = "drawbox=x=385:y=183:w=185:h=82:c=black:t=fill"
    for name, effect in (("clear", "null"), ("covered", mask),
                         ("partial", mask + ":enable='between(t,3,6)'")):
        clip = folder / (name + ".mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-i", source, "-vf", effect,
                        "-an", "-crf", "14", clip], check=True)
        start = perf_counter()
        words = adaptive(reader, clip, None)["Words"]
        print(name, len(words), "words in", round(perf_counter()-start, 2), "s", flush=True)
        if name == "clear":
            baseline, _ = evidence(reader, clip, retry=True)
            if not baseline or baseline != [{k: w[k] for k in w if k not in ("RegionStart", "RegionEnd", "Speaker")}
                                            for w in words]:
                raise RuntimeError("Clear reading changed")
        elif name == "covered" and words:
            raise RuntimeError("Unexpected reading under full cover")
        elif name == "partial":
            before = [w for w in words if w["RegionEnd"] <= 75]
            after = [w for w in words if w["RegionStart"] >= 150]
            if not before or not after or before + after != words:
                raise RuntimeError("Expected separate readings either side of the mask")


if __name__ == "__main__":
    reader = Reader()
    try:
        with tempfile.TemporaryDirectory() as folder:
            check(reader, Path(folder))
    finally:
        reader.detector.close()
