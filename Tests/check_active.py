"""Evaluate the studio fixture after inference. No edit labels go to the worker."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
samples = root/"data"/"samples"

def run(*args):
    return subprocess.check_output(args, text=True)

with tempfile.TemporaryDirectory() as name:
    temp=Path(name)
    video=temp/"visual.mp4"
    wav=temp/"audio.wav"
    run("ffmpeg","-v","error","-i",samples/"video"/"studio-pair.mp4","-an","-vf","fps=25","-crf","14",video,
        "-vn","-ac","1","-ar","16000",wav)
    turns=json.loads(run(sys.executable,root/"workers"/"diarize.py",wav,"0"))
    intervals=[dict(Start=t["Start"],End=t["End"],Speakers=[t["Speaker"]+1]) for t in turns]
    (temp/"intervals.json").write_text(json.dumps(intervals))
    def predict(audio):
        return json.loads(run(sys.executable,root/"workers"/"active.py",video,audio,temp/"intervals.json",temp/"overlay.mp4"))
    matched=predict(wav)
    run("ffmpeg","-v","error","-i",wav,"-af","areverse",temp/"reverse.wav")
    control=predict(temp/"reverse.wav")
    edit=json.loads((samples/"references"/"studio-pair.json").read_text())
    results=[]
    for t,m,c in zip(intervals,matched,control,strict=True):
        mid=(t["Start"]+t["End"])/2
        expected=next(e["Side"] for e in edit if e["Start"]<=mid<e["End"])
        results.append(dict(interval=t,expected=expected,observed=m,reverse=c))
    print(json.dumps(results,indent=2))
    assert any(r["observed"]["Face"] is not None for r in results)
    assert all(r["observed"]["Face"] is None or r["observed"]["Side"]==r["expected"] for r in results)
    assert all(r["reverse"]["Face"] is None for r in results)
