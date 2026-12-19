"""Visual pilot with silent samples. Report abstentions as deletions."""
from pathlib import Path
import json
from metrics_visual import words, edits
import sys
import subprocess

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/"workers"))
from lipread import Reader

data=root/"data"
samples=data/"samples"
dest=data/"visual-pilot"
dest.mkdir(exist_ok=True)
jobs=[]
for row in json.loads((data/"corpus"/"windows.json").read_text()):
    if row["Speaker"] not in ("roman","nisar","dart","webb") or int(row["Id"].split("-")[-1])>=5:
        continue
    key=row["Id"]
    video=samples/"video"/(key+".mp4")
    subprocess.run(["ffmpeg","-v","error","-y","-ss",str(row["Start"]),"-i",data/"nasa"/(row["Speaker"]+".webm"),
                    "-t",str(row["End"]-row["Start"]),"-map","0:v:0","-map","0:a:0","-vf","scale=960:-2","-crf","15",
                    "-c:a","aac",video],check=True)
    jobs.append((key,"interviews",video))
for video in sorted((samples/"video").glob("atom-??.mp4")):
    jobs.append((video.stem,"aircraft",video))

reader=Reader()
results=[]
with (dest/"predictions.jsonl").open("w") as output:
    for key,group,path in jobs:
        silent=dest/(key+".mp4")
        subprocess.run(["ffmpeg","-y","-v","error","-i",path,"-map","0:v:0","-an","-c:v","copy","-map_metadata","-1",silent],check=True)
        try:
            text=reader.read(silent)
        except ValueError as exc:
            if "Multiple prominent faces" not in str(exc):raise
            text=""
        row=dict(id=key,group=group,text=text)
        results.append(row)
        print(json.dumps(row),file=output,flush=True)
reader.detector.close()

for r in results:
    key=r["id"]
    label=samples/"references"/(key+".txt")
    if r["group"]=="interviews":
        label.write_text((data/"corpus"/"references"/label.name).read_text())
    truth=words(label.read_text())
    r.update(words=len(truth),edits=edits(truth,words(r["text"])))
for group in ("aircraft","interviews"):
    rows=[r for r in results if r["group"]==group]
    print(group,len(rows),"abstained",sum(not r["text"] for r in rows),"WER",sum(r["edits"] for r in rows)/sum(r["words"] for r in rows))
(dest/"scores.json").write_text(json.dumps(results,indent=2))
