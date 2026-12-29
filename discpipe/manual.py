"""Ask a person to name each title of a disc, and make a plan from the answers.

The answers go to manual.json after each one, so a person can quit and
continue later.
"""

import json
import re

from . import agent, evidence, jsonfile, notify, plan as planlib

EXTRA_TYPES = [t for t in agent.PLAN_SCHEMA["properties"]["items"]["items"]
               ["properties"]["extra_type"]["enum"] if t]
DEFAULT_TYPE = "featurette"


class Quit(Exception):
    pass


def ask(work_dir, inventory):
    """Give a plan, or None if the person quits before the end."""
    path = work_dir / "manual.json"
    draft = _load(path)
    files = {info["file"]: info for info in inventory}
    draft["titles"] = {f: a for f, a in draft["titles"].items() if f in files}
    try:
        if not draft["film"]:
            draft["film"] = _ask_film()
            jsonfile.write(path, draft)
        for number, info in enumerate(inventory, 1):
            if info["file"] not in draft["titles"]:
                _ask_title(draft, work_dir, info, number, len(inventory))
                jsonfile.write(path, draft)
        while True:
            choice = _confirm(draft, inventory)
            if choice == "y":
                return _plan(draft, inventory)
            if choice == "t":
                draft["film"] = _ask_film()
            else:
                _ask_title(draft, work_dir, inventory[choice - 1], choice, len(inventory))
            jsonfile.write(path, draft)
    except Quit:
        return None


def _load(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"film": None, "titles": {}}


def _input(question):
    try:
        return input(question).strip()
    except (EOFError, KeyboardInterrupt):
        notify.say("")
        raise Quit from None


def _ask_film():
    notify.say("")
    title = ""
    while not title:
        title = _input("Film title: ")
    year = ""
    while not re.fullmatch(r"\d{4}", year):
        year = _input("Year: ")
    return {"title": title, "year": year,
            "edition": _input("Edition (Enter for the theatrical version): ")}


def _ask_title(draft, work_dir, info, number, total):
    others = {_name(draft, answer) for file, answer in draft["titles"].items()
              if file != info["file"]} - {""}
    notify.say(f"\n[{number}/{total}] {info['file']}   {info['duration']}   "
               f"{info['width']}x{info['height']}   {info['audio_tracks']} audio, "
               f"{info['subtitle_tracks']} subtitle tracks")
    while True:
        notify.say("  m movie   e extra   r reject   f show frames   q quit")
        key = _input("  > ").lower()
        if key == "q":
            raise Quit
        if key == "f":
            evidence.open_sheets(work_dir, info["file"])
            continue
        if key == "r":
            answer = {"action": planlib.REJECT}
        elif key == "m":
            answer = {"action": planlib.FEATURE}
            if _name(draft, answer) in others:
                answer["edition"] = _input("  Another file has that name. Edition: ")
        elif key == "e":
            answer = _ask_extra()
        else:
            continue
        name = _name(draft, answer)
        if name in others:
            notify.say(f"  Another file has the name {name}")
            continue
        if key == "e" and not answer["name"]:
            continue
        notify.say(f"  {name or 'Rejected'}")
        draft["titles"][info["file"]] = answer
        return


def _ask_extra():
    name = _input("  Name: ")
    kind = None
    while name and kind not in EXTRA_TYPES:
        if kind is not None:
            notify.say("  One of: " + " ".join(EXTRA_TYPES))
        kind = _input(f"  Type (Enter for {DEFAULT_TYPE}): ").lower() or DEFAULT_TYPE
    return {"action": planlib.EXTRA, "name": name, "type": kind}


def _name(draft, answer):
    film = draft["film"]
    if answer["action"] == planlib.EXTRA:
        return f"{_safe(answer['name'])}-{answer['type']}.mkv"
    if answer["action"] == planlib.FEATURE:
        edition = _safe(answer.get("edition") or film["edition"])
        suffix = f" {{edition-{edition}}}" if edition else ""
        return f"{_safe(film['title'])} ({film['year']}){suffix}.mkv"
    return ""


def _safe(text):
    text = re.sub(r"\s*:\s+", " - ", text)
    return re.sub(r"[/:]", "-", text).strip().lstrip(".")


def _confirm(draft, inventory):
    """Give "y", "t" to change the film, or the number of a title to change."""
    names = [_name(draft, draft["titles"][info["file"]]) for info in inventory]
    notify.say("")
    for number, (info, name) in enumerate(zip(inventory, names), 1):
        notify.say(f"  {number}  {info['file']}")
        notify.say(f"     -> {name or 'Rejected'}")
    repeated = {n for n in names if n and names.count(n) > 1}
    for name in repeated:
        notify.say(f"\n  Two files have the name {name}")
    if not any(names):
        notify.say("\n  Each title is rejected.")
    while True:
        choice = _input("\ny use these names   t change the film   "
                        "a number to change that title   q quit\n> ").lower()
        if choice == "q":
            raise Quit
        if choice == "t" or (choice == "y" and any(names) and not repeated):
            return choice
        if choice.isdecimal() and 1 <= int(choice) <= len(inventory):
            return int(choice)


def _plan(draft, inventory):
    items = []
    for info in inventory:
        answer = draft["titles"][info["file"]]
        items.append({"file": info["file"], "action": answer["action"],
                      "new_name": _name(draft, answer),
                      "extra_type": answer.get("type", ""),
                      "confidence": "high", "evidence": "Named by hand",
                      "decision": planlib.ACCEPT})
    return {"title": draft["film"]["title"], "year": draft["film"]["year"],
            "items": items}
