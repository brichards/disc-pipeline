"""disc-rip <slug> rips the disc it names, or nothing.

With no slug it rips whatever is mounted first, which is right for the watcher
and wrong for a retry: a retry for one disc must not rip another.
"""

from pathlib import Path

import pytest

from discpipe import disc, manifest

FIRST = (Path("/Volumes/MEN_IN_BLACK"), disc.BLURAY)
SECOND = (Path("/Volumes/MEN_IN_BLACK_II"), disc.BLURAY)


@pytest.fixture
def rip(script, root, monkeypatch):
    stage = script("disc-rip")
    ripped = []
    monkeypatch.setattr(stage.config, "check_environment", lambda: None)
    monkeypatch.setattr(stage.disc, "find_discs", lambda: [FIRST, SECOND])
    monkeypatch.setattr(stage.disc, "fingerprint", lambda mount, kind: "fp-" + mount.name)
    monkeypatch.setattr(stage, "_run", lambda args, discs: ripped.append(discs) or 0)

    def run(*argv):
        monkeypatch.setattr("sys.argv", ["disc-rip", *argv])
        return stage.main(), ripped
    return run


def slug_of(found):
    mount, _ = found
    return disc.slugify(mount.name, "fp-" + mount.name)


def test_a_slug_rips_only_the_disc_it_names(rip):
    code, ripped = rip(slug_of(SECOND))

    assert ripped == [[SECOND]]


def test_a_slug_for_a_disc_not_in_the_drive_rips_nothing(rip):
    with pytest.raises(SystemExit):
        rip("some-other-disc-abc123")


def test_without_a_slug_the_mounted_disc_is_ripped(rip):
    """The watcher's path, which has no slug to give."""
    code, ripped = rip()

    assert ripped == [[FIRST, SECOND]]


def test_titles_are_recorded_for_a_disc_not_in_the_drive(rip):
    """A held decoy disc has been ejected; the choice must outlive that."""
    data = manifest.new("men-in-black-f1bb84", "fp-decoy", "MEN_IN_BLACK", "bluray")
    data["titles"] = [{"index": 4, "duration": "1:38:00", "seconds": 5880, "chapters": 28,
                       "size_bytes": 30 * 1000**3, "source_file": "00800.mpls",
                       "segment_map": "7", "output_name": "Men in Black-04.mkv"}]
    manifest.save(data)

    code, ripped = rip("men-in-black-f1bb84", "--titles", "00800.mpls")

    assert code == 0
    assert ripped == []
    assert manifest.overrides_load()["fp-decoy"]["titles"] == ["00800.mpls"]


def test_a_choice_by_word_is_recorded_for_a_disc_not_in_the_drive(rip):
    data = manifest.new("men-in-black-f1bb84", "fp-mib", "MEN_IN_BLACK", "bluray")
    manifest.save(data)

    rip("men-in-black-f1bb84", "--titles", "extras")

    assert manifest.overrides_load()["fp-mib"]["titles"] == "extras"


def test_titles_for_the_disc_in_the_drive_need_no_slug(rip):
    code, ripped = rip("--titles", "1")

    assert ripped == [[FIRST, SECOND]]


def test_titles_for_an_unknown_disc_are_refused(rip):

    with pytest.raises(SystemExit):
        rip("men-in-blak-typo", "--titles", "00800.mpls")

    assert manifest.overrides_load() == {}
