"""Build silent samples. Timing in manifest, text kept separately for evaluation."""
import json
import re
import subprocess
import tempfile
from pathlib import Path
from leaders import data, folder, sources, page

samples = data/'samples'


def seconds(stamp):
    h,m,s = stamp.replace(',', '.').split(':')
    return int(h)*3600 + int(m)*60 + float(s)


def windows(text):
    start = end = 0
    lines = []
    for block in re.split(r'\n\s*\n', text.strip()):
        parts = block.strip().splitlines()
        if len(parts) < 3 or ' --> ' not in parts[1]:
            continue
        a,b = map(seconds, parts[1].split(' --> '))
        line = re.sub(r'<[^>]*>|\[[^]]*\]|\([^)]*\)|≫|>>', '', ' '.join(parts[2:])).strip()
        line = re.sub(r'^(?:[A-Za-z.\-]+ ){0,6}[A-Za-z.\-]+:\s*', '', line)
        if not re.search('[a-zA-Z]', line) or re.fullmatch(r'[. ]*(?:TEST(?:ING)?[. ]*)+', line, re.I):
            continue
        if a < end - .05 or b <= a:
            continue
        a = max(a,end)
        if lines and (b-start > 12 or a-end > 2):
            if end-start >= 2:
                yield start,end,' '.join(lines)
            lines = []
        if not lines:
            start = a
        end = b
        lines.append(line)
    if lines and 2 <= end-start <= 12:
        yield start,end,' '.join(lines)


def build(key):
    source = folder / (key+'.webm')
    if not source.exists():
        return []
    manifest = folder / (key+'.json')
    if manifest.exists():
        saved = json.loads(manifest.read_text())
        if all((samples/'video'/(r['id']+'.mp4')).exists() and (samples/'references'/(r['id']+'.txt')).exists() for r in saved):
            return saved
    cues = list(windows(source.with_suffix('.srt').read_text(encoding='utf-8-sig')))
    edges = sorted({0.0} | {t for a,b,_ in cues for t in (a,b)})
    # Merge sub-frame gaps so the segment muxer cannot skip a boundary.
    times = [0.0]
    for t in edges[1:]:
        if t-times[-1] >= .08:
            times.append(t)
    if len(times) < 2:
        return []
    stamps = ','.join(map(str,times[1:]))
    rows = []
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        subprocess.run(['ffmpeg','-v','error','-i',source,'-map','0:v:0','-an','-map_metadata','-1',
                        '-vf','fps=25','-c:v','libx264','-preset','veryfast','-crf','15','-threads','4',
                        '-force_key_frames',stamps,'-f','segment','-segment_times',stamps,'-segment_time_delta','0.02',
                        '-reset_timestamps','1','-bf','0','-segment_list',tmp+'/segments.csv',tmp+'/%04d.mp4'],check=True)
        segments = [line.split(',') for line in Path(tmp,'segments.csv').read_text().splitlines()]
        for i,(start,end,caption) in enumerate(cues):
            match = next((name for name,a,b in segments if abs(float(a)-start)<.11 and abs(float(b)-end)<.11),None)
            if not match or end-start>12:
                continue
            # Reserve august-000 for the excluded microphone check.
            name = f'{key}-{i + (1 if key == "august" else 0):03}'
            Path(tmp,match).replace(samples/'video'/(name+'.mp4'))
            (samples/'references'/(name+'.txt')).write_text(caption+'\n')
            rows.append(dict(id=name,source=key,start=start,end=end,url=page(key)))
    if rows:
        manifest.write_text(json.dumps(rows,indent=2))
    print(key,len(rows),flush=True)
    return rows


if __name__ == '__main__':
    for sub in ['video','references']:
        (samples/sub).mkdir(parents=True,exist_ok=True)
    rows = [row for key in sources for row in build(key)]
    (samples/'news.json').write_text(json.dumps(rows,indent=2))
    print(len(rows),'clips')
