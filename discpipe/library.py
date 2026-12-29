"""The names of the shows that the media library has."""

import re

from . import config


def shows():
    """Give the show folders, or nothing if the library is not available."""
    try:
        return sorted(p.name for p in config.NAS_TV.iterdir()
                      if p.is_dir() and not p.name.startswith("."))
    except OSError:
        return []


def folder_for(show):
    """Give the folder of a show that is spelled differently, or the same name.

    The comparison ignores case, punctuation, and a year that only one name has.
    """
    names = shows()
    if show in names:
        return show
    title, year = _key(show)
    matches = [name for name in names if _key(name)[0] == title
               and (not year or _key(name)[1] in ("", year))]
    return matches[0] if len(matches) == 1 else show


def _key(name):
    title, year = re.fullmatch(r"(.*?)(?: \((\d{4})\))?", name.strip()).groups("")
    return re.sub(r"[\W_]", "", title.replace("&", "and")).casefold(), year
