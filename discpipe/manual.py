"""Ask a person to name each title of a disc, and make a plan from the answers.

The answers go to manual.json after each one, so a person can quit and
continue later.
"""

import json
import re

from . import agent, evidence, jsonfile, library, notify, plan as planlib

DEFAULT_TYPE = "featurette"

_EPISODE = re.compile(r"(?:s(\d+)e)?(\d+)(?:-e?(\d+))?")


class Quit(Exception):
    pass


def ask(work_dir, inventory):
    """Give a plan, or None if the person quits before the end."""
    path = work_dir / "manual.json"
    draft = _load(path)
    files = {info["file"] for info in inventory}
    draft["titles"] = {f: a for f, a in draft["titles"].items() if f in files}
    try:
        while True:
            if not draft["film"]:
                draft["film"] = _ask_film()
                _drop_other_type(draft)
                jsonfile.write(path, draft)
            for number, info in enumerate(inventory, 1):
                if info["file"] not in draft["titles"]:
                    _ask_title(draft, work_dir, info, number, len(inventory))
                    jsonfile.write(path, draft)
            choice = _confirm(draft, inventory)
            if choice == "y":
                return _plan(draft, inventory)
            if choice == "t":
                draft["film"] = None
            else:
                _ask_title(draft, work_dir, inventory[choice - 1], choice, len(inventory))
                jsonfile.write(path, draft)
    except Quit:
        return None


def _drop_other_type(draft):
    """A movie has no episodes, and a show has no feature. Ask for those titles again."""
    wrong = planlib.FEATURE if _is_tv(draft) else planlib.EPISODE
    draft["titles"] = {f: a for f, a in draft["titles"].items() if a["action"] != wrong}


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
    kind = None
    while kind not in ("", "m", "t"):
        kind = _input("Movie or TV show? m/t (Enter for movie): ").lower()
    if kind == "t":
        return _ask_show()
    title = ""
    while not title:
        title = _input("Film title: ")
    year = ""
    while not re.fullmatch(r"\d{4}", year):
        year = _input("Year: ")
    return {"title": title, "year": year,
            "edition": _input("Edition (Enter for the theatrical version): ")}


def _ask_show():
    title = ""
    while not title:
        title = _input("Show name: ")
    folder = library.folder_for(planlib.safe_name(title))
    if folder != title:
        notify.say(f"  Using the name {folder}")
        title = folder
    season = ""
    while not season.isdecimal():
        season = _input("Season (0 for specials): ")
    return {"media_type": planlib.TV, "title": title, "season": int(season)}


def _is_tv(draft):
    return draft["film"].get("media_type") == planlib.TV


def _ask_title(draft, work_dir, info, number, total):
    others = {_name(draft, answer) for file, answer in draft["titles"].items()
              if file != info["file"]} - {""}
    notify.say(f"\n[{number}/{total}] {info['file']}   {info['duration']}   "
               f"{info['width']}x{info['height']}   {info['audio_tracks']} audio, "
               f"{info['subtitle_tracks']} subtitle tracks")
    while True:
        first = ("4 or 4-5 or s02e04 episode" if _is_tv(draft) else "m movie")
        notify.say(f"  {first}   e extra   r reject   f show frames   q quit")
        key = _input("  > ").lower()
        if key == "q":
            raise Quit
        if key == "f":
            evidence.open_sheets(work_dir, info["file"])
            continue
        if key == "r":
            answer = {"action": planlib.REJECT}
        elif _is_tv(draft) and _EPISODE.fullmatch(key):
            season, episode, last = _EPISODE.fullmatch(key).groups()
            if last and int(last) <= int(episode):
                continue
            answer = {"action": planlib.EPISODE, "episode": int(episode),
                      "season": int(season) if season else None,
                      "last": int(last) if last else None}
        elif key == "m" and not _is_tv(draft):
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
    while name and kind not in agent.EXTRA_TYPES:
        if kind is not None:
            notify.say("  One of: " + " ".join(agent.EXTRA_TYPES))
        kind = _input(f"  Type (Enter for {DEFAULT_TYPE}): ").lower() or DEFAULT_TYPE
    return {"action": planlib.EXTRA, "name": name, "type": kind}


def _name(draft, answer):
    film = draft["film"]
    if answer["action"] == planlib.EXTRA:
        return f"{planlib.safe_name(answer['name'])}-{answer['type']}.mkv"
    if answer["action"] == planlib.EPISODE:
        season = film["season"] if answer["season"] is None else answer["season"]
        last = f"-e{answer['last']:02}" if answer["last"] else ""
        return (f"{planlib.safe_name(film['title'])} - "
                f"s{season:02}e{answer['episode']:02}{last}.mkv")
    if answer["action"] == planlib.FEATURE:
        edition = planlib.safe_name(answer.get("edition") or film["edition"])
        suffix = f" {{edition-{edition}}}" if edition else ""
        return f"{planlib.safe_name(film['title'])} ({film['year']}){suffix}.mkv"
    return ""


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
        choice = _input("\ny use these names   t change the film or show   "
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
    return {"title": draft["film"]["title"], "year": draft["film"].get("year", ""),
            "media_type": draft["film"].get("media_type", planlib.MOVIE),
            "items": items}
