"""Compare raw vs constrained visual review before opening any reference."""
import json,re,sys
from pathlib import Path

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/"workers"))
from visual_review import Reader,evidence,review,align
data=root/"data"
dest=data/"visual-pilot"
reader=Reader()
jobs=[f"{name}-{i:03}" for name in ("roman","nisar","dart","webb") for i in range(2)]
jobs+=["atom-01","atom-06","atom-11","atom-16"]
previous=(dest/"review.jsonl").read_text().splitlines() if "--resume" in sys.argv else []
with (dest/"review.jsonl").open("a" if previous else "w") as output:
    for key in jobs:
        if key in {json.loads(line)["id"] for line in previous}:continue
        try:
            entries,patches=evidence(reader,dest/(key+".mp4"))
        except ValueError as exc:
            if "Multiple prominent faces" not in str(exc): raise
            entries,patches=[],None
        review(entries,patches)
        print(json.dumps(dict(id=key,entries=entries)),file=output,flush=True)
reader.detector.close()

def words(s):
    return re.findall(r"[^\W_]+(?:'[^\W_]+)*",s.lower().replace("’","'"))

def distance(a,b):
    costs=list(range(len(b)+1))
    for x in a:
        tmp=[costs[0]+1]
        for j,y in enumerate(b):
            tmp.append(min(costs[j]+(x!=y),costs[j+1]+1,tmp[-1]+1))
        costs=tmp
    return costs[-1]

summary=[]
buckets={i:[0,0] for i in (1,2,3)}
for line in (dest/"review.jsonl").read_text().splitlines():
    row=json.loads(line)
    entries=row["entries"]
    truth=words((data/"samples"/"references"/(row["id"]+".txt")).read_text())
    original=words(" ".join(e["Word"] for e in entries))
    revised=words(" ".join(e["Options"][max(0,e.get("Choice",0))] for e in entries))
    if len(original)==len(entries) and entries:
        for a,b,e in zip(original,align(original,truth),entries):
            bucket=buckets[e["Votes"]]
            bucket[0]+=int(a==b)
            bucket[1]+=1
    summary.append(dict(id=row["id"],words=len(truth),baseline=distance(truth,original),review=distance(truth,revised),
                        abstained=not bool(entries),changed=original!=revised))
print(json.dumps(dict(clips=summary,exact_slots=buckets),indent=2))
