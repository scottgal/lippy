"""Rebuild development fixtures from publisher caption boundaries, without embedding text."""
from pathlib import Path
import csv
import re
import subprocess

root = Path(__file__).resolve().parents[1] / "data"
dest = root / "samples"
for folder in ("video", "references"):
    (dest / folder).mkdir(parents=True, exist_ok=True)

def seconds(stamp):
    h, m, s = stamp.split(":")
    return int(h)*3600 + int(m)*60 + float(s)

ranges = {
    "ozone": [(18,21),(22,24),(48,50),(31,33),(7,8)],
    "pollution": [(18,19),(20,21),(31,34),(50,51),(52,53)],
    "greenhouse": [(6,7),(15,16),(17,18),(27,30),(51,53)],
    "Snakes_on_Plane": [(8,9),(10,11),(12,14),(25,27),(39,40)],
}
with (dest / "manifest.csv").open("w", newline="") as f:
    table = csv.writer(f)
    table.writerow(["id","source","cue_start","cue_end","start","end","split","label"])
    index = 0
    for source, groups in ranges.items():
        raw = (root / "nasa" / (source+".vtt")).read_text(encoding="utf-8-sig")
        cues = {}
        for block in re.split(r"\n\s*\n", raw.strip()):
            lines = block.splitlines()
            if len(lines)<2 or not lines[0].isdigit():
                continue
            start, end = map(seconds, lines[1].split(" --> "))
            cues[int(lines[0])] = start, end, " ".join(lines[2:])
        for a,b in groups:
            index += 1
            key = f"atom-{index:02d}"
            start, end = cues[a][0], cues[b][1]
            text = " ".join(cues[i][2] for i in range(a,b+1))
            assert text.strip() and 0 < end-start < 10
            subprocess.run(["ffmpeg","-v","error","-y","-ss",str(start),"-i",root/"nasa"/(source+".webm"),
                            "-t",f"{end-start:.3f}","-map","0:v:0","-map","0:a:0","-map_metadata","-1",
                            "-c:v","libx264","-preset","veryfast","-crf","15","-c:a","aac","-b:a","160k",
                            dest/"video"/(key+".mp4")],check=True)
            (dest/"references"/(key+".txt")).write_text(text+"\n")
            table.writerow([key,source,a,b,start,end,"development","publisher caption, unverified"])
