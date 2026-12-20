"""Single 25 Hz clock for the player's visibility, captions and speech."""
from contextlib import contextmanager
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

FPS = 25
FRAME_MS = 1000 // FPS
STRIDE = FPS // 5
WINDOW_FRAMES = 12 * FPS


@contextmanager
def playback_video(video, stream):
    """Sample by presentation timestamp once, before either vision pass."""
    if stream['r_frame_rate'] == stream['avg_frame_rate'] == f'{FPS}/1':
        yield video
        return
    with TemporaryDirectory() as folder:
        path = Path(folder)/'timed.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-i', video, '-map', '0:v:0',
                        '-an', '-map_metadata', '-1', '-vf', f'fps={FPS}',
                        '-frames:v', str(WINDOW_FRAMES), '-preset', 'ultrafast', '-crf', '0', path], check=True)
        yield path
