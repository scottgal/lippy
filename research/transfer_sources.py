"""Fetch official NASA SVS pairs for the fixed alignment comparison."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess

OUT = Path(__file__).resolve().parents[1] / 'data' / 'transfer'
SOURCES = {
    'prykull': (13950, 'Cory_Prykull_canned', 'Cory_Prykull_canned'),
    'douglas': (13950, 'Donya_Douglas-Bradshaw', 'Donya_Douglas-Bradshaw'),
    'denevi': (14151, 'Brett_Denevi', 'Brett_Denevi_lunar_eclipse'),
    'petro': (14151, 'NoahPetro_1', 'Noah_Petro_lunar_eclipse'),
    'young': (14551, 'Alex_Young_canned_eclipse', 'Alex_Young_canned_eclipse'),
    'viall': (14551, 'Nicholeen_Viall_eclipse', 'Nicoleen_Viall_eclipse'),
}


def fetch(key, sources=SOURCES, folder=OUT):
    event, video, captions = sources[key]
    base = ('https://assets.science.nasa.gov/content/dam/science/cds/svs/a010000/'
            f'a0{event//100}00/a0{event}/')
    for ext, name in [('vtt', captions+'-en_US'), ('webm', video)]:
        dest = folder / f'{key}.{ext}'
        if dest.exists():
            continue
        tmp = dest.with_suffix('.'+ext+'.partial')
        subprocess.run(['curl','-fsSL','--retry','2','--max-time','180',
                        base+name+'.'+ext,'-o',tmp],check=True)
        tmp.replace(dest)
        print(dest.name, dest.stat().st_size, flush=True)


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(fetch, SOURCES))
