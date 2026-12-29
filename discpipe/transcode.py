"""Run transcode-video.rb on a file.

It writes its output into the current working directory, with the base name of
the input. It does not write over a file that exists.
"""

import contextlib
import os
import re
import shutil
from pathlib import Path

from . import probe, proc, ship

SCRIPT = "transcode-video.rb"

COMMON_ARGS = ["--add-audio", "all", "--add-subtitle", "all"]

# transcode-video.rb does not deinterlace by default. With comb-detect, decomb
# changes only the frames that have combing.
DEINTERLACE_ARGS = ["--extra", "comb-detect", "--extra", "decomb"]
COMBED_MINIMUM = 0.02

# transcode-video.rb runs HandBrakeCLI. Without it, the script fails on each
# file, not at the start.
REQUIRED = (SCRIPT, "HandBrakeCLI", "ffprobe")


# A disc does not carry AAC. Blu-ray permits LPCM, Dolby Digital, DD+, DTS,
# DTS-HD and TrueHD. DVD permits AC-3, DTS, PCM and MPEG audio. Thus a file with
# only AAC audio came from a transcoder, not from a disc.
TARGET_AUDIO = "aac"


def already_encoded(info):
    audio = (info or {}).get("audio") or []
    if not audio:
        return False
    return all((track.get("codec") or "").lower() == TARGET_AUDIO
               for track in audio)


def staging_for(work_dir):
    return Path(work_dir) / "transcoded" / ship.PARTIAL_DIR


def _staged(source, staging):
    staged = output_for(source, staging)
    staged.parent.mkdir(parents=True, exist_ok=True)
    staged.unlink(missing_ok=True)
    return staged


def adopt_encoded(source, out_dir, staging):
    """A hard link uses no extra space, but only in one file system."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    destination = output_for(source, out_dir)
    if destination.exists():
        return destination
    try:
        os.link(source, destination)
    except OSError:
        staged = _staged(source, staging)
        shutil.copy2(source, staged)
        os.replace(staged, destination)
        with contextlib.suppress(OSError):
            staged.parent.rmdir()
    return destination


def mode_args(height):
    """The default mode is 8-bit H.264, and it scales 4K down to 1080p."""
    return ["--mode", "hevc"] if (height or 0) > 1080 else []


def deinterlace_args(source, info):
    """A 4K disc cannot have interlaced video."""
    if (info["height"] or 0) > 1080:
        return []
    share = probe.combed(source, info["seconds"])
    return DEINTERLACE_ARGS if share >= COMBED_MINIMUM else []


def missing_tools():
    return [t for t in REQUIRED if shutil.which(t) is None]


def output_for(source, out_dir):
    return Path(out_dir) / (Path(source).stem + ".mkv")


# transcode-video.rb encodes in two passes, and HandBrake counts each pass as a task.
_ENCODING = re.compile(r"^Encoding: task (\d+) of (\d+), +([\d.]+) %")


def percent(line):
    match = _ENCODING.match(line)
    if not match:
        return None
    return int((100 * (int(match[1]) - 1) + float(match[3])) / int(match[2]))


def run(source, out_dir, staging, extra_args=(), on_line=None):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    destination = output_for(source, out_dir)
    staged = _staged(source, staging)

    code = proc.stream(
        [SCRIPT, str(Path(source).resolve()), *COMMON_ARGS, *extra_args],
        on_line,
        cwd=staged.parent,
    )
    if code == 0 and staged.exists():
        os.replace(staged, destination)
    staged.unlink(missing_ok=True)
    with contextlib.suppress(OSError):
        staged.parent.rmdir()
    return code, destination
