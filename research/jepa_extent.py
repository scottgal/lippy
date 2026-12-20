"""Ablate the size of the deliberately leaked target region around each gap."""
import csv
import json
import sys
import numpy as np
from jepa_trial import ROOT, FOLDER, load_parts, settings, recordings, SOURCES, projection, words, edits, reference
from lipread import decode


def extent(n,idx,radius):
    mask = np.zeros(n,dtype=bool)
    for gap in idx:
        mask[max(0,gap[0]-radius):gap[-1]+radius+1]=True
    return mask


def main():
    project=projection()
    tokens=json.loads((ROOT/'models/visual/tokens.json').read_text())
    writer=csv.writer(sys.stdout,lineterminator='\n')
    writer.writerow(['clip','radius','rows','edits'])
    config = settings()
    manifest = json.loads((FOLDER/'manifest.json').read_text())
    recordings(manifest)
    for item in manifest:
        name=item['clip']
        parts=list(load_parts(name,config))
        predictions=[]
        for radius in (0,1,2,5,10,15,40):
            text=[]
            count=0
            for p in parts:
                mixed=p['grey'].copy()
                mask=extent(len(mixed),p['idx'],radius)
                count+=int(mask.sum())
                mixed[mask]=p['clean'][mask]
                text.append(decode(project(mixed),tokens))
            predictions.append((radius,count,words(' '.join(text))))
        truth=reference(item,FOLDER,SOURCES)
        for radius,count,hyp in predictions:
            writer.writerow([name,radius,count,edits(truth,hyp)])


if __name__=='__main__':
    main()
