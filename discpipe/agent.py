"""What each agent gets from disc-identify, and what it must return.

The agent gets a prompt, an inventory, and contact sheets of the titles. It
returns a plan, and renames nothing. claude.py runs Claude Code as the agent.
"""

import dataclasses

from . import plan as planlib


@dataclasses.dataclass(frozen=True)
class Failure:
    message: str
    retryable: bool = False


PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "description": "Film or show name"},
        "year": {"type": "string"},
        "media_type": {"type": "string", "enum": ["movie", "tv"]},
        "disc_notes": {
            "type": "string",
            "description": "What this disc turned out to be, in a sentence or two",
        },
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "file": {"type": "string", "description": "Existing filename"},
                    "action": {
                        "type": "string",
                        "enum": ["feature", "episode", "extra", "reject", "unknown"],
                    },
                    "new_name": {
                        "type": "string",
                        "description": "Proposed filename, empty unless renaming",
                    },
                    "extra_type": {
                        "type": "string",
                        "enum": [
                            "behindthescenes", "deleted", "featurette", "interview",
                            "scene", "short", "trailer", "other", "",
                        ],
                    },
                    "confidence": {
                        "type": "string",
                        "enum": ["high", "medium", "low"],
                    },
                    "evidence": {
                        "type": "string",
                        "description": "Why. Title card text, runtime match, "
                                       "where the footage sits in the feature.",
                    },
                },
                "required": ["file", "action", "confidence", "evidence"],
            },
        },
        "missing_from_rip": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Extras the disc ships that were not ripped",
        },
    },
    "required": ["title", "media_type", "items"],
}


EXTRA_TYPES = [t for t in PLAN_SCHEMA["properties"]["items"]["items"]
               ["properties"]["extra_type"]["enum"] if t]


NAMING_RULES = """How to identify a file:

- Never name a file on duration alone. Duration narrows the candidates. Title
  cards, subtitle dialogue, and credits confirm them. A wrong name is worse
  than no name.
- Look up the specific disc release. blu-ray.com lists the special features of
  a release with their runtimes, which usually pins each extra. Editions
  differ: combo packs, 4K, and steelbooks have different extras.
- Files with the same opening can be alternate versions of one program. Compare
  their tails to tell them apart.
- Chunks of the main feature and credits-only files are common MakeMKV
  artifacts. Compare sampled frames with the feature at the same story beats.

How to identify an episode:

- Use the numbers of the aired order on TheTVDB, because Plex matches against
  them. Get the full list of the season, and not a summary of it.
- Some shows have two or more short segments in each half hour. TheTVDB gives
  each segment its own number, and Wikipedia can give one number to the half
  hour. Find out if a file has one segment or the full half hour.
- The order on the disc can differ from the aired order. Thus the position of a
  file is not proof of its number.
- Without a title card, match what happens in the frames, the guest names in the
  credits, and the text of the subtitles to the summary of the episode.
- A long file that plays the other files one after the other is a `reject`.

How to name a file:

- A feature is `Title (Year).mkv`. The theatrical version has no edition in its
  name. Only a different version has one, such as an extended or unrated cut:
  `Title (Year) {edition-Name}.mkv`.
- An episode is `Show - s01e02.mkv`, with no episode title. Specials are season
  00. One file with more than one episode is `Show - s01e02-e03.mkv`. Use one
  spelling of the show for each file. Add the year, `Show (Year) - s01e02.mkv`,
  only if more than one show has that name.
- An extra is `Descriptive Name-<extra_type>.mkv`. Plex shows everything before
  the last `-<extra_type>`, so use the real name of the extra from the disc, and
  do not put the name of the film or show before it.
- An extra that belongs to one episode is
  `Show - s01e02 - Descriptive Name-<extra_type>.mkv`. A second copy of an episode
  with a commentary is `Show - s01e02 - Commentary-behindthescenes.mkv`.
- Leave out characters that are awkward in a filename, such as `/` and `:`.
  `&`, `!`, and apostrophes are fine.

How to choose an extra_type:

- `featurette`: the default. Making-of pieces, cast and production profiles, an
  in-character comedy bit tied to the film, and anything where two types fit.
- `behindthescenes`: raw B-roll or on-set reels with no narrative shaping.
- `deleted`: deleted or extended scenes, also as a compilation.
- `scene`: one standalone scene presented on its own.
- `interview`: a sit-down interview that stands alone, not cut into a making-of.
- `short`: only a separate short film that can stand on its own outside this
  release.
- `trailer`: trailers and TV spots for this title only.
- `other`: gag reels, bloopers, and anything that fits nothing above.
"""


def check(plan, files=None):
    """Give the failure of a plan that disc-apply cannot use, or None.

    files has the names that the agent got. The claude CLI enforces the format
    by itself, but not each agent has a way to do that.
    """
    if not isinstance(plan, dict) or not isinstance(plan.get("title"), str):
        return Failure("the plan has no title")
    items = plan.get("items")
    if not isinstance(items, list) or not items:
        return Failure("the plan has no items")

    media_type = plan.get("media_type", planlib.MOVIE)
    if media_type not in PLAN_SCHEMA["properties"]["media_type"]["enum"]:
        return Failure(f"the plan has a wrong media_type: {media_type!r}")

    schema = PLAN_SCHEMA["properties"]["items"]["items"]
    for item in items:
        if not isinstance(item, dict):
            return Failure("the plan has an item that is not an object")
        name = item.get("file")
        for field in schema["required"]:
            if field not in item:
                return Failure(f"the plan has no {field} for {name}")
        for field, rule in schema["properties"].items():
            value = item.get(field, "")
            if not isinstance(value, str) or (
                    field in item and value not in rule.get("enum", [value])):
                return Failure(f"the plan has a wrong {field} for {name}: {value!r}")
        if files is not None and name not in files:
            return Failure(f"the plan has a file that is not in the rip: {name}")
    return _check_episodes(items, media_type)


def _check_episodes(items, media_type):
    shows = set()
    for item in items:
        action, name = item["action"], item.get("new_name", "")
        if action == (planlib.FEATURE if media_type == planlib.TV else planlib.EPISODE):
            return Failure(f"the plan has a {action} on a {media_type} disc: {item['file']}")
        if action == planlib.EPISODE:
            shows.add(planlib.show_of(name))
            if None in shows:
                return Failure(f"the plan has a wrong episode name for {item['file']}: "
                               f"{name!r}")
    if len(shows) > 1:
        return Failure(f"the plan has more than one show: {', '.join(sorted(shows))}")
    return None


def _known_shows(shows):
    if not shows:
        return ""
    names = "\n".join(f"- {show}" for show in shows)
    return f"""
The library has the show folders below. If the disc is one of these shows, use
the name of its folder as the show in each file name, also if the spelling is
different from TheTVDB. A different show with a similar name is not a match.

{names}
"""


def _known_disc(known):
    if not known or not known["names"]:
        return ""
    names = "\n".join(f"- {file}: {_known_name(item)}"
                      for file, item in known["names"].items())
    return f"""
TheDiscDb, a community database, has this exact disc. It is {known["title"]}
({known["year"]}), release "{known["release"]}", with these names:

{names}

The names are candidates. Confirm each one, as with any other source.
"""


def _known_name(item):
    number = f" {item['season']}x{item['episode']}" if item["episode"] else ""
    return f"{item['title']} ({item['type']}{number})"


def build_prompt(name, media_dir, inventory_file, frames_dir, scratch_dir, shows=(),
                 known=None):
    return f"""Identify every file in this rip.

Rip directory: {media_dir}
Inventory (durations, dimensions, stream layout): {inventory_file}
Contact sheets: {frames_dir}
Scratch space for any frames you pull yourself: {scratch_dir}

Two sheets per file. `--head.png` covers the first 75 seconds in 3-second
steps, which is where a title card lands once the studio logo clears.
`--scan.png` samples 16 frames across the whole runtime, for content and end
credits. You have ffmpeg and ffprobe if you need a frame the sheets do not
cover -- comparing tails, or checking whether a file duplicates part of the
feature. The scratch directory already exists.

The folder is named "{name}", which is a strong hint at the film or show but not
proof. Confirm it, and set `media_type`. Then look up what this specific disc release actually ships so you
can match extras by name and runtime.

{NAMING_RULES}{_known_shows(shows)}{_known_disc(known)}
Rules that matter here:

- Do not rename anything. Produce a proposal. A separate reviewed step applies it.
- Files that are chunks of the main feature, credits-only titles, or trailers
  for other films or shows are not extras. Mark them `reject` and say what they are.
- A file you cannot place gets `unknown`, not a guess.
- `evidence` is the field a human reads to approve in one second. Make it
  specific: the title card text, the runtime that matched and its source, or
  where in the feature the footage sits.
- Set `confidence` honestly. `high` means a title card or an exact published
  runtime. Duration alone is `medium` at best. Episodes of one season have almost
  the same runtime, so for an episode `high` means a title card, or story details
  that match only one summary."""
