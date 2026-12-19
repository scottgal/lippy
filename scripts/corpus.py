"""Build non-overlapping caption windows. Only timing and audio reach the recogniser."""
from pathlib import Path
import json, re, subprocess, wave

root = Path(__file__).resolve().parents[1] / "data"
out = root/"corpus"
for folder in ("audio","references"):
    (out/folder).mkdir(parents=True,exist_ok=True)

def secs(s):
    h,m,t = s.split(":")
    return float(h)*3600+int(m)*60+float(t)

def groups(vtt):
    batch=[]
    for block in re.split(r"\n\s*\n",vtt.replace("\ufeff","").strip()):
        lines=block.strip().splitlines()
        if len(lines)<3 or not lines[0].isdigit(): continue
        a,b=map(secs,lines[1].split(" --> "))
        text=" ".join(lines[2:]).strip()
        text=text.replace("[slate]","").strip()
        if not text: continue
        if batch and (a-batch[-1][1]>1 or b-batch[0][0]>12):
            yield batch
            batch=[]
        batch.append((a,b,text))
    if batch: yield batch

manifest=[]
for source in ["ozone","pollution","greenhouse","Snakes_on_Plane","roman","nisar","dart","webb"]:
    base=root/"nasa"/source
    split="confirmation" if source in ("dart","webb") else "holdout" if source in ("roman","nisar") else "development"
    pcm=subprocess.check_output(["ffmpeg","-v","error","-i",str(base)+".webm","-vn","-ac","1","-ar","16000","-f","s16le","-"])
    previous=0
    for i,batch in enumerate(groups(base.with_suffix(".vtt").read_text())):
        start,end=batch[0][0],batch[-1][1]
        if end-start<2: continue
        assert start>=previous and end<=len(pcm)/32000+.1,(source,start,end,previous)
        previous=end
        key=f"{source}-{i:03}"
        with wave.open(str(out/"audio"/(key+".wav")),"wb") as w:
            w.setparams((1,2,16000,0,"NONE",""))
            w.writeframes(pcm[round(start*16000)*2:round(end*16000)*2])
        (out/"references"/(key+".txt")).write_text(" ".join(t[2] for t in batch))
        manifest.append(dict(Id=key,Speaker=source,Split=split,Start=start,End=end,Cues=len(batch)))
    print(source,len([x for x in manifest if x["Speaker"]==source]))
(out/"windows.json").write_text(json.dumps(manifest,indent=2))
