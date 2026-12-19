"""Two moving faces, alternating original audio. The edit list is evaluation-only."""
from pathlib import Path
import subprocess, json
base=Path(__file__).resolve().parents[1]/"data"/"samples"
video=base/"video"
refs=base/"references"
subprocess.run(["ffmpeg","-v","error","-y","-i",video/"atom-01.mp4","-i",video/"atom-12.mp4",
                "-filter_complex","[0:v]crop=480:500:84:0,scale=480:500,fps=25[l];[1:v]crop=480:500:306:0,scale=480:500,fps=25[r];[l][r]hstack=shortest=1[v];[0:a]atrim=end=2.8,asetpts=PTS-STARTPTS[a];[1:a]atrim=start=2.8,asetpts=PTS-STARTPTS[b];[a][b]concat=n=2:v=0:a=1[m]",
                "-map","[v]","-map","[m]","-c:v","libx264","-crf","16","-c:a","aac",video/"duet.mp4"],check=True)
(refs/"duet.json").write_text(json.dumps([{"Start":0,"End":2.8,"Side":"left"},{"Start":2.8,"End":5.78,"Side":"right"}]))

# Cleaner pair. Left starts with Roman cue 1 and audio changes to NISAR cue 4.
nasa=base.parent/"nasa"
subprocess.run(["ffmpeg","-v","error","-y","-ss","11.344","-t","18.978","-i",nasa/"roman.webm",
                "-ss","10.593","-t","18.978","-i",nasa/"nisar.webm","-filter_complex",
                "[0:v]crop=1080:1080,scale=512:512,fps=25,setsar=1[l];[1:v]crop=720:720,scale=512:512,fps=25,setsar=1[r];"
                "[l][r]hstack=shortest=1[v];[0:a]atrim=end=9.385,asetpts=PTS-STARTPTS[a];"
                "[1:a]atrim=start=9.385,asetpts=PTS-STARTPTS[b];[a][b]concat=n=2:v=0:a=1[m]",
                "-map","[v]","-map","[m]","-c:v","libx264","-crf","16","-c:a","aac",video/"studio-pair.mp4"],check=True)
(refs/"studio-pair.json").write_text(json.dumps([{"Start":0,"End":9.385,"Side":"left"},{"Start":9.385,"End":18.978,"Side":"right"}]))
def cue_text(source,first,last):
    blocks=(nasa/(source+".vtt")).read_text().replace("\ufeff","").split("\n\n")
    return " ".join(" ".join(b.splitlines()[2:]) for b in blocks if b and b.splitlines()[0].isdigit() and first<=int(b.splitlines()[0])<=last)
(refs/"studio-pair.txt").write_text(cue_text("roman",1,4)+" "+cue_text("nisar",4,6))
