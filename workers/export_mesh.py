"""Export a silent excerpt using the same sampled frames and landmarks as playback."""
from pathlib import Path
import subprocess
import sys
import tempfile

import cv2
import numpy as np

from face_mesh import render, mesh, outline, lips


def draw(frame, faces, opacity):
    image = frame.copy()
    for face in faces:
        points = np.rint(face * 16).astype(np.int32)
        width = abs(face[454, 0] - face[234, 0])

        def lines(edges, colour, weight, alpha):
            layer = image.copy()
            cv2.polylines(layer, points[edges], False, colour, weight, cv2.LINE_AA, 4)
            cv2.addWeighted(layer, alpha, image, 1-alpha, 0, dst=image)

        if width >= 80:
            lines(mesh, (255,226,106), 1, .34 * min(1, width/165))
        lines(outline, (245,255,135), 1, .75)
        lines(lips, (70,30,90), 3, .60)
        lines(lips, (145,134,255), 1, 1)
        for index in (61, 291, 13, 14):
            cv2.circle(image, tuple(points[index]), 24, (217,229,255), -1, cv2.LINE_AA, 4)
    return cv2.addWeighted(image, opacity, frame, 1-opacity, 0)


def export(source, target, start, duration, opacity):
    target = Path(target).absolute()
    suffix = target.suffix.lower()
    if suffix not in (".gif", ".mp4") or Path(source).resolve() == target.resolve():
        raise ValueError("Choose a different GIF or MP4 file")
    if not 0 <= opacity <= 1 or not 0 < duration <= 4 or not 0 <= start < float("inf"):
        raise ValueError("Invalid export range or opacity")
    encoder = None
    detected = False
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        output = Path(folder)/("mesh"+suffix)

        def write(frame, faces):
            nonlocal encoder, detected
            detected |= bool(faces)
            if encoder is None:
                h, w = frame.shape[:2]
                options = ["-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
                if suffix == ".gif":
                    filters = ("fps=25/2:round=up,scale='min(720,iw)':-2:flags=lanczos,split[a][b];"
                               "[a]palettegen[p];[b][p]paletteuse=dither=bayer:diff_mode=rectangle")
                    options = ["-filter_complex", filters, "-loop", "0"]
                encoder = subprocess.Popen(["ffmpeg","-v","error","-f","rawvideo","-pix_fmt","bgr24",
                    "-s",f"{w}x{h}","-r","25","-i","pipe:0","-an",*options,output], stdin=subprocess.PIPE)
            encoder.stdin.write(draw(frame, faces, opacity).tobytes())

        try:
            render(source, str(start), str(duration), write)
        finally:
            if encoder is not None:
                try:
                    encoder.stdin.close()
                finally:
                    encoder.wait()
        if not detected or encoder is None or encoder.returncode or not output.stat().st_size:
            raise RuntimeError("No visible mesh or encoding failed")
        output.replace(target)


if __name__ == "__main__":
    export(sys.argv[1], sys.argv[2], *map(float, sys.argv[3:]))
