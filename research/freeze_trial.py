"""Exercise the player visibility scan on real files and compressed stills."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'workers'))
from visibility import Visibility, readable_spans
from video_clock import playback_video
from visual_review import video_stream


def freeze(source, output):
    # Use an interior frame, preserve codec noise and strip all audio.
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '3', '-i', source,
                    '-map', '0:v:0', '-an', '-vf',
                    'trim=end_frame=1,setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration=4,fps=25',
                    '-frames:v', '100', '-crf', '18', output], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('clips', type=Path, nargs='+')
    parser.add_argument('--freeze', action='store_true', help='make a four-second still from each source')
    args = parser.parse_args()
    scanner = Visibility()
    failed = False
    with tempfile.TemporaryDirectory() as folder:
        for source in args.clips:
            video = source
            if args.freeze:
                video = Path(folder) / 'still.mp4'
                freeze(source, video)
            with playback_video(video, video_stream(video)) as timed:
                rows = scanner.scan(timed, None)
            count = sum(r['State'] == 'frozen' for r in rows)
            spans = list(readable_spans(rows))
            print(source.stem, f'{count}/{len(rows)} frozen', spans, flush=True)
            # A face rejected by visibility also abstains. Report it separately.
            if args.freeze:
                failed |= bool(spans) or len(rows) != 20
            else:
                failed |= count > 0
    return int(failed)


if __name__ == '__main__':
    sys.exit(main())
