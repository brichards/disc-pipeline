"""Collect what identifies each ripped title: an inventory and contact sheets.

inventory.json has the ffprobe data of each file. frames/ has two contact
sheets for each file. No agent is necessary.
"""

import subprocess
from pathlib import Path

from . import jsonfile, notify, probe


def inventory_path(work_dir):
    return work_dir / "inventory.json"


def frames_dir(work_dir):
    return work_dir / "frames"


def gather(files, work_dir, refresh=False):
    """Write the evidence, and give the inventory of the files that can be read."""
    frames = frames_dir(work_dir)
    inventory = []
    for index, path in enumerate(files, 1):
        info = probe.ffprobe(path)
        if not info:
            notify.say(f"  [{index}/{len(files)}] {path.name}: unreadable, skipping")
            continue

        head = frames / f"{path.stem}--head.png"
        if refresh or not head.exists():
            info["sheets"] = probe.contact_sheets(path, info["seconds"], frames)
        else:
            info["sheets"] = {"head": head.name, "scan": f"{path.stem}--scan.png"}
        inventory.append(info)
        notify.say(
            f"  [{index}/{len(files)}] {path.name}  {info['duration']}  "
            f"{info['width']}x{info['height']}  "
            f"{info['audio_tracks']}a/{info['subtitle_tracks']}s"
        )
    jsonfile.write(inventory_path(work_dir), inventory)
    return inventory


def open_sheets(work_dir, file):
    stem = Path(file).stem
    sheets = [frames_dir(work_dir) / f"{stem}--{kind}.png" for kind in ("head", "scan")]
    found = [s for s in sheets if s.exists()]
    if not found:
        notify.say("   (no contact sheets for this file)")
        return
    subprocess.run(["open", *[str(s) for s in found]], check=False)
