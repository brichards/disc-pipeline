"""Decode a ripped file in full, and report the errors of its decoders.

disc-verify uses it for each title with read errors.
"""

import dataclasses
import re
import subprocess


def hms(seconds):
    seconds = int(seconds)
    return f"{seconds // 3600}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"


# ffmpeg starts each message with the name of the component that sent it. The
# null muxer reports timestamps that are not monotonic at the error level, and
# DVD MPEG-2 gives such timestamps in normal playback. Only the decoders report
# damage to the picture and the sound.
_MUXER_NOISE = re.compile(r"^\[null @ ")

_PROGRESS = re.compile(r"^(\w+)=(.*)$")

SAME_PLACE = 10


@dataclasses.dataclass(frozen=True)
class Check:
    errors: list
    times: list
    finished: bool

    @property
    def clean(self):
        return self.finished and not self.errors


def decode(path):
    """ffmpeg gives no time with a decoder error.

    With -progress on the same stream, each error comes after the time that
    the decoder got to.
    """
    command = ["ffmpeg", "-v", "error", "-stats_period", "0.5", "-progress", "pipe:2",
               "-i", str(path), "-f", "null", "-"]
    result = subprocess.run(command, capture_output=True, text=True, check=False)

    errors, times, now = [], [], 0
    for line in result.stderr.splitlines():
        progress = _PROGRESS.match(line)
        if progress:
            if progress[1] == "out_time_us" and progress[2].isdigit():
                now = int(progress[2]) // 1_000_000
        elif line.strip() and not _MUXER_NOISE.match(line):
            errors.append(line)
            times.append(now)
    return Check(errors, times, result.returncode == 0)


def places(times):
    """Errors that are close together are one damaged place."""
    found, last = [], None
    for at in times:
        if last is None or at - last > SAME_PLACE:
            found.append(at)
        last = at
    return found


def describe(title):
    """Name a title, and the times of its damage."""
    found = [hms(at) for at in title.get("verify", {}).get("places", [])]
    if not found:
        return f"title {title['index']}"
    if len(found) > 3:
        found[3:] = [f"{len(found) - 3} more"]
    comma = "," if len(found) > 2 else ""
    times = f"{comma} and ".join(filter(None, [", ".join(found[:-1]), found[-1]]))
    return f"title {title['index']}, around {times}"
