"""Sort the titles of a disc from their metadata, before the rip.

disc-rip records the triage in the manifest, and holds a decoy disc for review.
disc-identify names the titles after the rip.
"""

from . import config

FEATURE = "feature"
EXTRA = "extra"
UNKNOWN = "unknown"


def classify(title, longest_seconds):
    if title.seconds >= config.FEATURE_MIN_SECONDS and title.chapters >= 12:
        return FEATURE
    if title.seconds >= 0.9 * longest_seconds and longest_seconds > 0:
        return FEATURE
    if title.chapters <= 2 and len(title.audio) <= 1:
        return EXTRA
    if title.seconds < config.FEATURE_MIN_SECONDS:
        return EXTRA
    return UNKNOWN


def decoy_cluster(titles):
    """A decoy disc has many versions of the feature.

    Each version adds different short segments from one set of segments. The
    versions have almost the same duration, size and stream layout, so the
    metadata cannot identify the correct one. Their chapter counts differ,
    because each added segment moves the chapter marks.
    """
    if not titles:
        return []
    longest = max(titles, key=lambda t: t.seconds)
    if longest.seconds < config.FEATURE_MIN_SECONDS:
        return []

    low = longest.seconds * (1 - config.DECOY_DURATION_TOLERANCE)
    high = longest.seconds * (1 + config.DECOY_DURATION_TOLERANCE)
    pool = set(longest.segments)

    cluster = []
    for title in titles:
        if not low <= title.seconds <= high:
            continue
        segments = set(title.segments)
        if pool and segments:
            shared = len(segments & pool) / len(segments)
            if shared < config.DECOY_SEGMENT_OVERLAP:
                continue
        cluster.append(title)
    return cluster


def segment_order_consistency(titles):
    """The versions on a decoy disc keep the segments of one order.

    Each version uses a subset of the segments, in the same order. A disc that
    only has several long titles does not show this pattern.
    """
    import itertools

    agree = disagree = 0
    votes = {}
    for title in titles:
        position = {seg: i for i, seg in enumerate(title.segments)}
        for a, b in itertools.combinations(sorted(position), 2):
            order = position[a] < position[b]
            if (a, b) in votes:
                if votes[(a, b)] == order:
                    agree += 1
                else:
                    disagree += 1
            else:
                votes[(a, b)] = order
    total = agree + disagree
    return 1.0 if total == 0 else agree / total


def copies(records):
    """Give the index of the title to keep for each title that is a copy of it.

    A Blu-ray segment number is the name of an .m2ts file, so titles with the
    same segments and the same runtime have the same video.
    """
    groups = {}
    for record in records:
        if record["source_file"] and record["segment_map"]:
            key = (record["segment_map"], record["seconds"])
            groups.setdefault(key, []).append(record)

    copy_of = {}
    for group in groups.values():
        best = max(group, key=lambda r: (r["chapters"] > 0,
                                         r["audio_tracks"] + r["subtitle_tracks"]))
        copy_of.update({r["index"]: best["index"] for r in group if r is not best})
    return copy_of


def features(records):
    """Give the longest title, and each title within 5% of its runtime."""
    films = [r for r in records if r["seconds"] >= config.FEATURE_MIN_SECONDS]
    longest = max((r["seconds"] for r in films), default=0)
    return [r for r in films if r["seconds"] >= 0.95 * longest]


def skips(records, choice):
    """Give the reason to skip each title that the choice leaves out.

    A copyright notice has no audio track. If more than one title can be the
    feature, "feature" and "extras" skip all of them.
    """
    reasons = {r["index"]: "no audio" for r in records if not r["audio_tracks"]}
    heard = [r for r in records if r["index"] not in reasons]
    reasons.update((index, f"copy of title {best}")
                   for index, best in copies(heard).items())
    if choice == "all":
        return reasons

    left = [r for r in heard if r["index"] not in reasons]
    films = features(left)
    for record in left:
        if record not in films:
            if choice == "feature":
                reasons[record["index"]] = "not the feature"
        elif len(films) > 1:
            reasons[record["index"]] = "can be the feature"
        elif choice == "extras":
            reasons[record["index"]] = "the feature"
    return reasons


def summarize(titles, min_length):
    keep = [t for t in titles if t.seconds >= min_length]
    longest = max((t.seconds for t in keep), default=0)
    cluster = decoy_cluster(keep)

    return {
        "titles_seen": len(titles),
        "titles_over_minimum": len(keep),
        "longest_seconds": longest,
        "decoy_cluster_size": len(cluster),
        "obfuscated": len(cluster) > config.DECOY_CLUSTER_THRESHOLD,
        "segment_order_consistency": (
            round(segment_order_consistency(cluster), 4) if cluster else None
        ),
        "classifications": {
            str(t.index): classify(t, longest) for t in keep
        },
    }
