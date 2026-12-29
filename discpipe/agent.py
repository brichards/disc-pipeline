"""What each agent gets from disc-identify, and what it must return.

The agent gets a prompt, an inventory, and contact sheets of the titles. It
returns a plan, and renames nothing. claude.py runs Claude Code as the agent.
"""

import dataclasses


@dataclasses.dataclass(frozen=True)
class Failure:
    message: str
    retryable: bool = False


PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "description": "Film or show name"},
        "year": {"type": "string"},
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
                        "enum": ["feature", "extra", "reject", "unknown"],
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
    "required": ["title", "items"],
}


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
    return None


def build_prompt(name, media_dir, inventory_file, frames_dir, scratch_dir):
    return f"""Invoke the plex-media-namer skill, then identify every file in this rip.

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

The folder is named "{name}", which is a strong hint at the film but not proof.
Confirm it, then look up what this specific disc release actually ships so you
can match extras by name and runtime.

Rules that matter here:

- Do not rename anything. Produce a proposal. A separate reviewed step applies it.
- Files that are chunks of the main feature, credits-only titles, or trailers
  for other films are not extras. Mark them `reject` and say what they are.
- A file you cannot place gets `unknown`, not a guess.
- `evidence` is the field a human reads to approve in one second. Make it
  specific: the title card text, the runtime that matched and its source, or
  where in the feature the footage sits.
- Set `confidence` honestly. `high` means a title card or an exact published
  runtime. Duration alone is `medium` at best."""
