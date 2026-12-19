"""Fetch bounded excerpts and public English TimedText tracks separately from Commons."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote
import subprocess
import html
import re

data = Path(__file__).resolve().parents[1] / 'data'
folder = data / 'leaders'
sources = {
    'obama': '082810 WeeklyAddress OBAMA',
    'oval': 'President Trump and Ukrainian President Zelenskyy in Oval Office, Feb. 28, 2025',
    'sept': 'President Trump Participates in a Bilateral Meeting with the President of Ukraine Sept 25 2019',
    'august': 'President Trump Participates in a Bilateral Meeting with the President of Ukraine (20250818)',
    'biden': 'President Biden Addresses the Nation, July 14, 2024 (no ASL)',
    'trudeau': 'Prime Minister Trudeau delivers a message on Eid al-Adha - 2019',
    'canada': 'President Biden Participates in a Bilateral Meeting with Justin Trudeau, Prime Minister of Canada',
    'starmer': 'President Trump Participates in a Press Conference with Prime Minister Keir Starmer',
    'barbados': 'Vice President Harris Meets with Mia Amor Mottley, Prime Minister of Barbados',
    'australia': 'President Trump Meets with Prime Minister Malcolm Turnbull of Australia',
    'clinton': 'Press Briefing with President Obama and President Clinton',
    'sanders': 'Press Briefing with Press Secretary Sarah Sanders nov 27 2018',
    'singapore': 'Vice President Harris Holds a Bilateral Meeting With Prime Minister Lee Hsien Loong of Singapore',
    'biden-farewell': 'President Biden Delivers his Farewell Address from the Oval Office',
    'uk': 'President Trump Participates in a Joint Press Conference with the Prime Minister of the UK',
    'un': 'President Trump Addresses the 73rd Session of the United Nations General Assembly',
}


def page(key):
    return 'https://commons.wikimedia.org/wiki/File:' + quote(sources[key].replace(' ', '_') + '.webm', safe=',()')


def fetch(key):
    video = folder / (key+'.webm')
    captions = folder / (key+'.srt')
    if video.exists() and captions.exists():
        return
    cmd = ['curl','-fsSL','--retry','2','--max-time','180']
    try:
        body = subprocess.check_output(cmd+[page(key)]).decode()
        track = re.search(r'//commons.wikimedia.org/w/index.php\?title=TimedText:[^"]+?en.srt&amp;action=raw', body)
        link = re.search(r'https://upload.wikimedia.org/[^" ]+?480p.vp9.webm"', body)
        if not link or key == 'obama':
            link = re.search(r'https://upload.wikimedia.org/wikipedia/commons/[0-9a-f]/[^" ]+?webm\?utm',body)
        if not track or not link:
            raise ValueError('Missing English track or video stream')
        subprocess.run(cmd+['https:'+html.unescape(track.group()),'-o',captions], check=True)
        part = video.with_suffix('.part')
        subprocess.run(cmd+['-r','0-74999999' if key=='obama' else '0-39999999','--max-filesize','80000000',link.group().split('?')[0].rstrip('"'),'-o',part], check=True)
        part.replace(video)
        print(key,video.stat().st_size,flush=True)
    except (ValueError,subprocess.CalledProcessError) as error:
        print(key,error,flush=True)


if __name__ == '__main__':
    folder.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(fetch,sources))
