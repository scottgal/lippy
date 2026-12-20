"""Compare the standard reader with face mesh alignment on identical silent clips."""
from pathlib import Path
import hashlib
import json
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "workers"))
from lipread import Reader, aligned, crop, mesh_points
from visual_review import video_stream
from metrics_visual import pilot_reference, words, edits


def mesh_crop(path, reader):
    points = mesh_points(path)
    return None if points is None else aligned(path, points, reader.reference)


def baseline(path, reader):
    return crop(path, reader.detector, reader.reference, use_mesh=False)


def automatic(path, reader):
    return crop(path, reader.detector, reader.reference)


def sparse(path, reader):
    return crop(path, reader.detector, reader.reference, half_rate=True)


def face_first(path, reader):
    return crop(path, reader.detector, reader.reference, face_first=True)


def face_sparse(path, reader):
    return crop(path, reader.detector, reader.reference, face_first=True, half_rate=True)


def flow(path, reader):
    from flow_alignment import flow_midpoint
    return crop(path, reader.detector, reader.reference, half_rate=True, midpoint=flow_midpoint)


def trial(reader, path, methods):
    video_stream(path)
    with tempfile.TemporaryDirectory() as folder:
        prepared = Path(folder) / (path.stem + ".mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0",
                        "-an", "-map_metadata", "-1", "-vf", "fps=25,scale='min(1280,iw)':-2",
                        "-crf", "12", str(prepared)], check=True)
        return compare(reader, prepared, methods)


def compare(reader, path, methods):
    row = {"clip": path.stem}
    transcripts = {}
    for method in methods:
        start = time.perf_counter()
        patches = method(path, reader)
        elapsed = time.perf_counter() - start
        text = None
        if patches is not None:
            # Fallback paths can produce identical inputs. Reuse only exact matches.
            centre = patches[:, 4:92, 4:92]
            key = hashlib.sha256(centre.tobytes()).digest()
            if key not in transcripts:
                transcripts[key] = reader.infer(centre)[0]
            text = transcripts[key]
        row[method.__name__] = dict(seconds=round(elapsed, 3), text=text)
    return row


if __name__ == "__main__":
    methods = [baseline, mesh_crop, automatic, sparse, face_first, face_sparse, flow]
    scored = []
    reader = Reader()
    try:
        for i, source in enumerate(sys.argv[1:]):
            path = Path(source)
            row = trial(reader, path, methods[::-1] if i % 2 else methods)
            try:
                truth = pilot_reference(ROOT, path.stem)
            except FileNotFoundError:
                row['unscored'] = 'Missing reference'
            else:
                row['words'] = len(truth)
                for method in methods:
                    result = row[method.__name__]
                    result['errors'] = edits(truth, words(result['text'] or ''))
                scored.append(row)
            print(json.dumps(row), flush=True)
    finally:
        reader.detector.close()

    total = sum(r["words"] for r in scored)
    if len(scored) != len(sys.argv)-1:
        print('Incomplete references. Aggregate withheld.', file=sys.stderr)
    elif total:
        for method in methods:
            results = [r[method.__name__] for r in scored]
            count = sum(bool(r["text"]) for r in results)
            errors = sum(r["errors"] for r in results)
            seconds = statistics.median(r["seconds"] for r in results)
            print(f"{method.__name__}: {count}/{len(results)} with words, "
                  f"{errors}/{total} edits ({errors/total:.1%}), "
                  f"median crop time {seconds:.3f}s", file=sys.stderr)
