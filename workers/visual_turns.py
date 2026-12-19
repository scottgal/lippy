"""Two visible faces, one on each side. Never use audio to choose a mouth."""
from contextlib import ExitStack
import numpy as np
from face_mesh import tracker, locate
from lipread import frames


def observe(path):
    samples = []
    with ExitStack() as stack:
        pair = [stack.enter_context(tracker()) for _ in range(2)]
        for i,frame in enumerate(frames(path)):
            if i%2:
                continue
            h,w = frame.shape[:2]
            if w < 1.35*h:
                return []
            sides = []
            for n,detector in enumerate(pair):
                left = 0 if n==0 else int(w*.50)
                faces = locate(detector,frame[:int(h*.8),left:left+int(w*.5)],i*40)
                if len(faces)!=1:
                    sides.append(None)
                    continue
                face = faces[0]
                face[:,0] += left
                mouth = np.linalg.norm(face[61]-face[291])
                if mouth<14 or abs(face[1,0]-w*(.25+.5*n)) > w*.22:
                    sides.append(None)
                    continue
                eyes = [face[[33,133]].mean(0),face[[263,362]].mean(0)]
                points = np.array([*eyes,face[2],face[[61,291,13,14]].mean(0)])
                sides.append((points,np.linalg.norm(face[13]-face[14])/mouth))
            samples.append(sides)
    return samples


def motion(samples,side):
    valid = [(i,pair[side]) for i,pair in enumerate(samples) if pair[side] is not None]
    if len(valid)<max(9,.8*len(samples)):
        return None
    # Do not carry a face identity across a cut, jump or long gap.
    if any(j-i>4 or np.linalg.norm(a[0][2]-b[0][2])>np.linalg.norm(a[0][0]-a[0][1])*.55
           for (i,a),(j,b) in zip(valid,valid[1:])):
        return None
    gap = np.array([v[1] for _,v in valid])
    return float(np.percentile(gap,90)-np.percentile(gap,10)), float(np.mean(abs(np.diff(gap))))


if __name__=='__main__':
    import sys
    for path in sys.argv[1:]:
        samples=observe(path)
        print(path, [[tuple(round(x,3) for x in m) if (m:=motion(samples[i:i+25],side)) else None
                      for side in [0,1]] for i in range(0,len(samples),25)],flush=True)


def winner(scores):
    if None in scores:
        return None
    for side in (0,1):
        spread,speed = scores[side]
        quiet,drift = scores[1-side]
        if spread>=.08 and speed>=.018 and quiet<.06 and drift<.016:
            return side
    return None


def turns(samples):
    # At 12.5 Hz use non-overlapping two-second blocks, merging only neighbours.
    intervals = []
    for start in range(0,len(samples),25):
        block = samples[start:start+25]
        side = winner([motion(block,i) for i in (0,1)])
        if side is None:
            continue
        end = start+len(block)
        if intervals and intervals[-1][1:]==(start,side) and motion(samples[intervals[-1][0]:end],side):
            start = intervals.pop()[0]
        intervals.append((start,end,side))
    return intervals


def read_turns(reader,path):
    from lipread import aligned
    from visual_review import read_patches
    samples = observe(path)
    entries = []
    for start,end,side in turns(samples):
        points = []
        for pair in samples[start:end]:
            points.extend([None if pair[side] is None else pair[side][0],None])
        patches = aligned(path,points,reader.reference,start=start*2)
        if patches is None:
            continue
        for word in read_patches(reader,patches):
            word.update(Frame=word['Frame']+start*2,Side=('Left','Right')[side])
            entries.append(word)
    return entries
