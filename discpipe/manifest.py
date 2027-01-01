"""The state of each disc, and the ledger of each disc ever seen.

manifest.json in each disc folder records the stage and the titles of the
disc. The ledger, ledger.jsonl in the queue root, records each disc by its
fingerprint, and stays after disc-cleanup deletes the disc folder.
overrides.json in the queue root records the titles to rip for a disc.
"""

import json
import time

from . import config, jsonfile

VERSION = 1

QUEUED = "queued"
RIPPED = "ripped"
IDENTIFIED = "identified"
APPLIED = "applied"
TRANSCODED = "transcoded"
SHIPPED = "shipped"
DONE = "done"
HELD = "held"

GATE_STATES = (IDENTIFIED, SHIPPED, HELD)


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def new(slug, fingerprint, label, disc_type):
    return {
        "version": VERSION,
        "slug": slug,
        "fingerprint": fingerprint,
        "label": label,
        "disc_type": disc_type,
        "state": QUEUED,
        "held_reason": None,
        "created": now(),
        "updated": now(),
        "titles": [],
        "rip": {"exit_code": None, "warnings": [], "ripped_at": None},
        "keep_source": "ask",
    }


def disc_dir(slug):
    return config.ROOT / slug


def path_for(slug):
    return disc_dir(slug) / "manifest.json"


def load(slug):
    with open(path_for(slug), encoding="utf-8") as fh:
        return json.load(fh)


def find(slug):
    try:
        return load(slug)
    except (OSError, ValueError):
        return None


def save(data):
    data["updated"] = now()
    jsonfile.write(path_for(data["slug"]), data)


def queue_dirs():
    if not config.ROOT.exists():
        return []
    return [path for path in sorted(config.ROOT.iterdir())
            if path.is_dir() and not path.name.startswith(".")]


def all_discs():
    if not config.ROOT.exists():
        return []
    found = (find(p.parent.name) for p in sorted(config.ROOT.glob("*/manifest.json")))
    return [data for data in found if data is not None]


def hold(data, reason, retryable=False, stage=None, flags=""):
    """flags has the flags that the command of the stage needs to clear the hold."""
    data["state"] = HELD
    data["held_reason"] = reason
    data["held_retryable"] = bool(retryable)
    data["held_flags"] = flags
    if stage:
        data["held_stage"] = stage
    save(data)
    return data


def advance(data, state):
    data["state"] = state
    data["held_reason"] = None
    save(data)
    return data


def advance_slug(slug, state):
    return advance(load(slug), state)


def subdir(slug, name):
    path = disc_dir(slug) / name
    path.mkdir(parents=True, exist_ok=True)
    return path


def ledger_append(entry):
    config.ensure_root()
    with open(config.LEDGER, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


def ledger_find(value, key="fingerprint"):
    if not config.LEDGER.exists():
        return None
    match = None
    with open(config.LEDGER, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if entry.get(key) == value:
                match = entry
    return match


OTHER_TITLES = {"feature": "extras", "extras": "feature"}


def titles_left(fingerprint, choice=None):
    """Give the choice to rip, or None if the ledger has all of it.

    With no choice, use the recorded choice for the disc, or else the default.
    """
    choice = choice or title_choice(fingerprint)
    entry = ledger_find(fingerprint)
    if entry is None:
        return choice
    other = OTHER_TITLES.get(entry.get("ripped"))
    return other if choice in (other, "all") else None


def record_rip(data):
    """Add a rip to the ledger once all of its titles are good."""
    choice = data["rip"].get("titles") or "all"
    entry = ledger_find(data["fingerprint"])
    if entry is None:
        ledger_append({
            "fingerprint": data["fingerprint"],
            "label": data["label"],
            "disc_type": data["disc_type"],
            "slug": data["slug"],
            "first_seen": data["created"],
            "shipped_as": None,
            "ripped": choice if isinstance(choice, str) else ",".join(choice),
        })
    elif titles_left(data["fingerprint"], choice):
        ledger_append({**entry, "ripped": "all"})


# The errors that disc-verify gives a title. ffmpeg decodes a damaged title to
# its end, but not an unreadable title.
DAMAGED = "does not decode cleanly"
UNREADABLE = "cannot be decoded to its end"


def damaged_titles(data):
    return [t for t in data.get("titles", []) if t.get("rip", {}).get("error") == DAMAGED]


def accepted_damage(data):
    return [t for t in data.get("titles", [])
            if t.get("rip", {}).get("accepted", {}).get("overrode") == DAMAGED]


def has_failed_titles(data):
    return any(t.get("rip", {}).get("status") == "failed" for t in data.get("titles", []))


def blocked(fingerprint, slug, choice=None):
    """Give the reason not to rip a disc that is in the ledger, or None."""
    entry = ledger_find(fingerprint)
    data = find(slug)
    if entry is None or (data and has_failed_titles(data)):
        return None
    if not titles_left(fingerprint, choice):
        other = OTHER_TITLES.get(entry.get("ripped"))
        if other:
            return (f"Already ripped, {entry['ripped']} only. "
                    f"For the rest: disc-rip {slug} --titles {other}")
        return (f"Already ripped as {entry.get('shipped_as') or entry.get('slug')}. "
                "Use disc-rip --force to rip it again.")
    if data and data.get("rip", {}).get("exit_code") == 0:
        return ("The first rip is still in the queue. After it ships, finish it with "
                "disc-cleanup, then insert the disc again.")
    return None


def overrides_load():
    if not config.OVERRIDES.exists():
        return {}
    try:
        with open(config.OVERRIDES, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return {}


def title_choice(fingerprint):
    return overrides_load().get(fingerprint, {}).get("titles") or config.TITLES


def overrides_set(fingerprint, titles, note=""):
    data = overrides_load()
    data[fingerprint] = {"titles": titles, "note": note, "recorded": now()}
    config.ensure_root()
    jsonfile.write(config.OVERRIDES, data)
    return data
