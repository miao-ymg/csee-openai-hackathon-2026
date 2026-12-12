#!/usr/bin/env python3
"""Extract timestamps and locally inspectable frames from the bounded media sample."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess

from imageio_ffmpeg import get_ffmpeg_exe, read_frames

from psai_a11y_review import SAMPLES


def extract_frame(source, target, timestamp):
    if target.exists():
        return
    subprocess.run(
        [get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-ss", f"{timestamp:.3f}",
         "-i", str(source), "-frames:v", "1", "-vf", "scale=1280:-1",
         "-q:v", "3", "-y", str(target)],
        check=True,
    )


def extract(source):
    stream = read_frames(str(source))
    try:
        duration = next(stream)["duration"]
    finally:
        stream.close()
    folder = source.parent / "frames"
    folder.mkdir(exist_ok=True)
    for fraction in (0.008, 0.1, 0.23, 0.36, 0.49, 0.62, 0.75, 0.86, 0.94, 0.985):
        timestamp = min(duration * fraction, duration - 0.15)
        extract_frame(source, folder / f"frame-{timestamp:06.2f}.jpg", timestamp)
    sample = SAMPLES.get(source.parent.name.replace("__", "/"))
    if sample:
        timing = source.parent / "timing"
        timing.mkdir(exist_ok=True)
        for timestamp in sample[-1]:
            extract_frame(source, timing / f"{timestamp:06.2f}.jpg", timestamp)
    (source.parent / "duration_seconds.txt").write_text(f"{duration:.3f}\n")
    print(f"{source.parent.name} {duration:.3f} sec", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scratch", type=Path)
    args = parser.parse_args()
    recordings = sorted((args.scratch / "psai-a11y-media").glob("*/*/screen.mp4"))
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(extract, recordings))


if __name__ == "__main__":
    main()
