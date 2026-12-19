"""Read a fixed region of silent 25 fps video. Split at gaps and implausible jumps."""
import numpy as np
from face_mesh import tracker, locate
from lipread import aligned, frames


def observations(path, x, y):
    with tracker() as detector:
        for i, frame in enumerate(frames(path)):
            if i % 2:
                continue
            h, w = frame.shape[:2]
            size = int(.44*min(w,h))
            left = int(np.clip(w*x-size/2,0,w-size))
            top = int(np.clip(h*y-size/2,0,h-size))
            faces = locate(detector,frame[top:top+size,left:left+size],i*40)
            if len(faces) != 1:
                yield None
                continue
            face = faces[0]+[left,top]
            width = np.linalg.norm(face[61]-face[291])
            if width < 12 or np.linalg.norm(face[1]-[w*x,h*y]) > .32*size:
                yield None
                continue
            points = np.array([face[[33,133]].mean(0),face[[263,362]].mean(0),
                               face[2],face[[61,291,13,14]].mean(0)])
            yield points, np.linalg.norm(face[13]-face[14])/width


def stretches(samples):
    spans = []
    for index, sample in enumerate(samples):
        if sample is None:
            continue
        points = sample[0]
        if spans:
            last = spans[-1][1]
            jump = np.linalg.norm(samples[last][0][2]-points[2])
            eye_distance = np.linalg.norm(points[0]-points[1])
            if index-last <= 4 and jump <= eye_distance*.70:
                spans[-1][1] = index
                continue
        spans.append([index,index])
    for start, end in spans:
        # 23 samples at 12.5 Hz. Require visible, changing lip aperture.
        if end-start < 22:
            continue
        region = samples[start:end+1]
        gaps = np.array([s[1] for s in region if s is not None])
        if len(gaps) < .85*len(region) or np.ptp(np.percentile(gaps,[90,10])) < .08:
            continue
        if np.mean(abs(np.diff(gaps))) >= .018:
            yield start, region


def read_focus(reader, path, x, y, decode):
    entries = []
    for start, region in stretches(list(observations(path,x,y))):
        points = []
        for observation in region:
            points.extend([None if observation is None else observation[0], None])
        patches = aligned(path,points,reader.reference,start=start*2)
        if patches is None:
            continue
        for word in decode(reader,patches):
            word['Frame'] += start*2
            word['RegionStart'] = start*2
            word['RegionEnd'] = start*2+len(patches)
            entries.append(word)
    return entries
