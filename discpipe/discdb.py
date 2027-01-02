"""Look up a disc or a film in TheDiscDb, a public database of disc contents.

A disc lookup sends a hash of the file sizes of the disc. A film search sends
the title that a person types. No account is necessary.
"""

import http.client
import json
import re
import urllib.error
import urllib.request

from . import notify

URL = "https://thediscdb.com"
TIMEOUT = 10

FEATURE = "MainMovie"
EPISODE = "Episode"

_SEARCH = """query($title: String!) {
  mediaItems(first: 10, where: {title: {contains: $title}, type: {eq: "Movie"}}) {
    nodes { title year }
  }
}"""

# A file on an SMB share cannot have these characters in its name.
_NOT_IN_A_NAME = re.compile(r'[\\*?"<>|]')


def find_disc(data):
    """Give what the database has for the disc of a manifest, or None.

    "names" has the name of each title, by the file that disc-rip wrote.
    """
    if not data.get("content_hash"):
        return None
    return _ask(lambda: _disc(data, _fetch(f"/api/dischash/{data['content_hash']}")))


def search(title):
    """Give the title and year of each film with this text in its title."""
    found = _ask(lambda: [
        {"title": _clean(film["title"]), "year": str(film["year"])}
        for film in _fetch("/graphql", {"query": _SEARCH, "variables": {"title": title}})
        ["data"]["mediaItems"]["nodes"]])
    return found or []


def _ask(question):
    try:
        return question()
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            notify.say(f"TheDiscDb is not available: {exc}")
    except (OSError, http.client.HTTPException) as exc:
        notify.say(f"TheDiscDb is not available: {exc}")
    except (ValueError, KeyError, TypeError, AttributeError):
        notify.say("TheDiscDb gave an answer that disc-identify cannot read")
    return None


def _fetch(path, body=None):
    request = urllib.request.Request(
        URL + path,
        data=json.dumps(body).encode("utf-8") if body else None,
        headers={"Content-Type": "application/json"} if body else {})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return json.load(response)


def _disc(data, found):
    names = {}
    for title in data["titles"]:
        file = title.get("rip", {}).get("output")
        item = next((t["item"] for t in found["titles"]
                     if t.get("item") and _same_title(title, t)), None)
        if file and item:
            names[file] = {"type": item["type"], "title": _clean(item["title"]),
                           "season": item.get("season"), "episode": item.get("episode")}
    return {"title": _clean(found["media"]["title"]), "year": str(found["media"]["year"]),
            "tv": found["media"]["type"] == "Series",
            "release": found["release"].get("title") or "",
            "names": names}


def _same_title(ours, theirs):
    """MakeMKV gives no source file for a DVD title, but the database has its number."""
    if ours["segment_map"] != theirs.get("segment_map"):
        return False
    if ours["source_file"]:
        return ours["source_file"] == theirs.get("source_file")
    return ours["size_bytes"] == theirs.get("size")


def _clean(text):
    return " ".join(_NOT_IN_A_NAME.sub("", text).split())
