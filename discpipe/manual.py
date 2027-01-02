"""Ask a person to name each title of a disc, and make a plan from the answers.

The answers go to manual.json after each one, so a person can quit and
continue later. TheDiscDb suggests the names.
"""

import collections
import json
import re

from . import agent, discdb, evidence, jsonfile, library, notify, plan as planlib

DEFAULT_TYPE = "featurette"

_TYPES = {"DeletedScene": "deleted", "Trailer": "trailer", "Interview": "interview",
          "Scene": "scene", "Short": "short", "Other": "other"}

_EPISODE = re.compile(r"(?:s(\d+)e)?(\d+)(?:-e?(\d+))?")


class Quit(Exception):
    pass


def ask(work_dir, inventory, known=None):
    """Give a plan, or None if the person quits before the end.

    known has what TheDiscDb has for the disc.
    """
    path = work_dir / "manual.json"
    draft = _load(path)
    files = {info["file"] for info in inventory}
    draft["titles"] = {f: a for f, a in draft["titles"].items() if f in files}
    try:
        while True:
            if not draft["film"]:
                draft["film"] = _ask_known(known) or _ask_film()
                _drop_other_type(draft)
                jsonfile.write(path, draft)
            for number, info in enumerate(inventory, 1):
                if info["file"] not in draft["titles"]:
                    _ask_title(draft, work_dir, info, number, len(inventory), known)
                    jsonfile.write(path, draft)
            choice = _confirm(draft, inventory)
            if choice == "y":
                return _plan(draft, inventory)
            if choice == "t":
                draft["film"] = None
            else:
                _ask_title(draft, work_dir, inventory[choice - 1], choice, len(inventory),
                           known)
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


def _ask_known(known):
    if not known:
        return None
    release = f", {known['release']}" if known["release"] else ""
    notify.say(f"\nTheDiscDb has this disc: {known['title']} ({known['year']}){release}")
    if _input("Use it? y/n (Enter for yes): ").lower() not in ("", "y"):
        return None
    if not known["tv"]:
        return {"title": known["title"], "year": known["year"], "edition": _ask_edition()}
    seasons = collections.Counter(
        int(item["season"]) for item in known["names"].values()
        if (item["season"] or "").isdecimal())
    return _show(known["title"], seasons.most_common(1)[0][0] if seasons else None)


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
    film = _choose(title, discdb.search(title))
    if film:
        return {**film, "edition": _ask_edition()}
    year = ""
    while not re.fullmatch(r"\d{4}", year):
        year = _input("Year: ")
    return {"title": title, "year": year, "edition": _ask_edition()}


def _choose(title, films):
    if not films:
        return None
    for number, film in enumerate(films, 1):
        notify.say(f"  {number}  {film['title']} ({film['year']})")
    while True:
        choice = _input(f"A number to use that film (Enter to keep {title}): ")
        if not choice:
            return None
        if choice.isdecimal() and 1 <= int(choice) <= len(films):
            return films[int(choice) - 1]


def _ask_edition():
    return _input("Edition (Enter for the theatrical version): ")


def _ask_show():
    title = ""
    while not title:
        title = _input("Show name: ")
    return _show(title)


def _show(title, season=None):
    folder = library.folder_for(planlib.safe_name(title))
    if folder != title:
        notify.say(f"  Using the name {folder}")
        title = folder
    while season is None:
        answer = _input("Season (0 for specials): ")
        season = int(answer) if answer.isdecimal() else None
    return {"media_type": planlib.TV, "title": title, "season": season}


def _is_tv(draft):
    return draft["film"].get("media_type") == planlib.TV


def _suggestion(draft, item):
    """Give the answer that accepts a name of TheDiscDb, or None."""
    if not item:
        return None
    if item["type"] == discdb.FEATURE:
        return None if _is_tv(draft) else {"action": planlib.FEATURE}
    if item["type"] == discdb.EPISODE:
        number = _EPISODE.fullmatch(f"s{item['season']}e{item['episode']}")
        return _episode(number) if number and _is_tv(draft) else None
    return {"action": planlib.EXTRA, "name": item["title"],
            "type": _TYPES.get(item["type"], DEFAULT_TYPE)}


def _episode(match):
    season, episode, last = match.groups()
    return {"action": planlib.EPISODE, "episode": int(episode),
            "season": int(season) if season else None,
            "last": int(last) if last else None}


def _ask_title(draft, work_dir, info, number, total, known=None):
    others = {_name(draft, answer) for file, answer in draft["titles"].items()
              if file != info["file"]} - {""}
    notify.say(f"\n[{number}/{total}] {info['file']}   {info['duration']}   "
               f"{info['width']}x{info['height']}   {info['audio_tracks']} audio, "
               f"{info['subtitle_tracks']} subtitle tracks")
    item = known["names"].get(info["file"]) if known else None
    suggestion = _suggestion(draft, item)
    while True:
        if suggestion:
            notify.say(f"  Enter for {_name(draft, suggestion)}")
        first = ("4 or 4-5 or s02e04 episode" if _is_tv(draft) else "m movie")
        notify.say(f"  {first}   e extra   r reject   f show frames   q quit")
        key = _input("  > ").lower()
        if key == "q":
            raise Quit
        if key == "f":
            evidence.open_sheets(work_dir, info["file"])
            continue
        if not key and suggestion:
            answer = dict(suggestion)
        elif key == "r":
            answer = {"action": planlib.REJECT}
        elif _is_tv(draft) and _EPISODE.fullmatch(key):
            answer = _episode(_EPISODE.fullmatch(key))
            if answer["last"] and answer["last"] <= answer["episode"]:
                continue
        elif key == "m" and not _is_tv(draft):
            answer = {"action": planlib.FEATURE}
        elif key == "e":
            answer = _ask_extra(item["title"] if item else "")
        else:
            continue
        if answer["action"] == planlib.FEATURE and _name(draft, answer) in others:
            answer["edition"] = _input("  Another file has that name. Edition: ")
        name = _name(draft, answer)
        if name in others:
            notify.say(f"  Another file has the name {name}")
            continue
        if key == "e" and not answer["name"]:
            continue
        notify.say(f"  {name or 'Rejected'}")
        draft["titles"][info["file"]] = answer
        return


def _ask_extra(suggested):
    hint = f" (Enter for {suggested})" if suggested else ""
    name = _input(f"  Name{hint}: ") or suggested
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
