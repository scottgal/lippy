"""Assemble known speaker changes from separate NASA clips for development."""
import json
import subprocess
from pathlib import Path

base = Path(__file__).resolve().parents[1] / "data" / "samples"
keys = ["atom-01", "atom-13", "atom-02", "atom-09"]
args = ["ffmpeg", "-v", "error", "-y"]
timeline = []
elapsed = 0
for key, label in zip(keys, "ABAC"):
    path = base / "video" / (key + ".mp4")
    args += ["-i", str(path)]
    length = float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration",
                                           "-of","csv=p=0",path]))
    timeline.append(dict(source=key, speaker=label, start=elapsed, end=elapsed+length))
    elapsed += length
subprocess.run(args+["-filter_complex","".join(f"[{i}:v][{i}:a]" for i in range(4))+
                     "concat=n=4:v=1:a=1[v][a]", "-map","[v]","-map","[a]","-c:v","libx264",
                     "-preset","veryfast","-crf","16","-c:a","aac",base/"video"/"atom-mix.mp4"],check=True)
refs = base/"references"
(refs/"atom-mix.txt").write_text(" ".join((refs/(key+".txt")).read_text().strip() for key in keys)+"\n")
(refs/"atom-mix.json").write_text(json.dumps(timeline,indent=2))
