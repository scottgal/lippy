"""Validate the local news library without feeding references into a model."""
import json
from concurrent.futures import ThreadPoolExecutor
import subprocess
from leaders import data

samples = data/'samples'
rows = json.loads((samples/'news.json').read_text())
views = json.loads((samples/'visibility.json').read_text())


def check(row):
    key = row['id']
    assert key in views and (samples/'references'/(key+'.txt')).read_text().strip(), key
    media = json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries',
        'stream=codec_type:format=duration','-of','json',samples/'video'/(key+'.mp4')]))
    assert [s['codec_type'] for s in media['streams']] == ['video'], key
    assert abs(float(media['format']['duration'])-(row['end']-row['start'])) < .14, key


assert len(set(row['id'] for row in rows)) == len(rows)
with ThreadPoolExecutor(3) as pool:
    list(pool.map(check,rows))
print(len(rows),'silent samples verified')
