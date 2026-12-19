"""Compare interpolation during alignment, then language suggestions, on identical muted inputs."""
from pathlib import Path
import json
import sys
import cv2
from metrics_visual import words, edits

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "workers"))
from visual_review import Reader, evidence
from reconstruct import reconstruct

pilot = root / "data/visual-pilot"
reader = Reader()
rows = []
with (pilot / "mouth.jsonl").open("w") as out:
    for path in sorted(pilot.glob("*.mp4")):
        row = dict(id=path.stem, linear="", cubic="", context="")
        try:
            entries, _ = evidence(reader, path)
            row["linear"] = " ".join(e["Word"] for e in entries)
            patches = reader.patches(path, cv2.INTER_CUBIC)
            if patches is not None:
                row["cubic"] = reader.infer(patches[:,4:92,4:92])[0]
            reconstruct(entries)
            row["context"] = " ".join(e.get("Suggestion", e["Word"]) for e in entries)
        except ValueError as ex:
            if "Multiple prominent faces" not in str(ex):
                raise
        rows.append(row)
        print(json.dumps(row), file=out, flush=True)
reader.detector.close()

for aircraft in [True, False]:
    group = [r for r in rows if r["id"].startswith("atom") == aircraft]
    for variant in ["linear", "cubic", "context"]:
        total = errors = 0
        for row in group:
            truth = words((root / "data/samples/references" / (row["id"] + ".txt")).read_text())
            total += len(truth)
            errors += edits(truth, words(row[variant]))
        print("aircraft" if aircraft else "interviews", len(group), variant, errors, total, errors/total)
