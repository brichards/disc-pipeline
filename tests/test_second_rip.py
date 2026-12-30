"""A disc ripped for only its feature or only its extras can be ripped for the rest."""

import json
import shutil
from argparse import Namespace
from pathlib import Path

import pytest

from discpipe import config, disc, makemkv, manifest

FINGERPRINT = "abc123def456"
SLUG = "the-matrix-abc123"
SOUND = [makemkv.Stream(kind="Audio")]
FEATURE = makemkv.Title(index=0, seconds=8160, duration="2:16:00", source_file="00800.mpls",
                        segment_map="1", output_name="The Matrix-00.mkv", streams=SOUND)
EXTRA = makemkv.Title(index=1, seconds=900, duration="0:15:00", source_file="00100.mpls",
                      segment_map="2", output_name="The Matrix-01.mkv", streams=SOUND)
MOUNT = Path("/Volumes/THE_MATRIX")


@pytest.fixture
def drive(script, root, monkeypatch):
    """One disc, and each command that can find it."""
    drive = Namespace(rip=script("disc-rip"), watch=script("disc-watch"),
                      run=script("disc-run"), ripped=[], ejected=[], started=[],
                      alerts=[], space=10**12)

    def rip_title(number, index, raw_dir, min_length, on_percent=None):
        drive.ripped.append(index)
        (raw_dir / [FEATURE, EXTRA][index].output_name).write_bytes(b"")
        return 0, [], ""

    monkeypatch.setattr(disc, "find_discs", lambda: [(MOUNT, disc.BLURAY)])
    monkeypatch.setattr(disc, "fingerprint", lambda mount, kind: FINGERPRINT)
    monkeypatch.setattr(disc, "eject", lambda mount: drive.ejected.append(mount) or (True, ""))
    monkeypatch.setattr(disc, "available_bytes", lambda path: drive.space)
    monkeypatch.setattr(makemkv, "scan", lambda number, min_length: (
        makemkv.DiscInfo(titles=[FEATURE, EXTRA]), "scan"))
    monkeypatch.setattr(makemkv, "rip", rip_title)
    monkeypatch.setattr(config, "check_environment", lambda: None)
    monkeypatch.setattr(drive.rip, "_duration_matches", lambda path, seconds, kind: True)
    monkeypatch.setattr(drive.rip.notify, "alert",
                        lambda title, message: drive.alerts.append(message))
    monkeypatch.setattr(drive.watch.drainer, "start", lambda: drive.started.append(True))

    def rip(choice="all", **flags):
        monkeypatch.setattr(config, "TITLES", choice)
        drive.ripped.clear()
        drive.ejected.clear()
        args = Namespace(**{"disc": 0, "force": False, "dry_run": False, "redo": False,
                            "no_eject": False, "wait": False, "titles": None, **flags})
        return drive.rip._run(args, disc.find_discs())

    drive.insert = rip
    return drive


def leave_the_queue():
    shutil.rmtree(config.ROOT / SLUG)


@pytest.mark.parametrize("first, second, ripped", [
    ("feature", "extras", [1]), ("feature", "all", [1]),
    ("extras", "feature", [0]), ("extras", "all", [0]),
])
def test_a_second_rip_takes_only_the_rest(drive, first, second, ripped):
    drive.insert(first)
    leave_the_queue()

    drive.insert(second)

    assert drive.ripped == ripped
    assert manifest.ledger_find(FINGERPRINT)["ripped"] == "all"


@pytest.mark.parametrize("first, second", [
    ("feature", "feature"), ("all", "extras"), ("all", "all"),
])
def test_a_disc_with_nothing_left_is_ejected(drive, first, second):
    drive.insert(first)
    leave_the_queue()

    drive.insert(second)

    assert drive.ripped == [] and drive.ejected == [MOUNT]


def test_a_disc_ripped_before_the_ledger_recorded_a_choice_is_complete(drive):
    manifest.ledger_append({"fingerprint": FINGERPRINT, "slug": SLUG, "shipped_as": None})

    drive.insert("extras")

    assert drive.ripped == [] and drive.ejected == [MOUNT]


def test_a_list_of_titles_counts_as_complete(drive):
    drive.insert(titles="0")
    leave_the_queue()
    manifest.overrides_set(FINGERPRINT, "extras")

    drive.insert()

    assert drive.ripped == []


def test_a_disc_still_in_the_queue_is_not_ripped_again(drive):
    """Both rips in one folder transcode the feature again, and collide in the library."""
    drive.insert("feature")

    drive.insert("extras")

    assert drive.ripped == [] and drive.ejected == [MOUNT]


def test_a_second_rip_held_for_space_is_retried(drive):
    drive.insert("feature")
    leave_the_queue()
    drive.space = 0
    drive.insert("extras")
    drive.space = 10**12

    drive.insert("extras")

    assert drive.ripped == [1]


@pytest.mark.parametrize("shipped_as", [
    "/Volumes/Media/Movies/Mr. Film (1999).mkv",
    "/Volumes/Media/Movies/Mr. Film (1999) {edition-Unrated}.mkv",
    "/Volumes/Media/Movies/Mr. Film (1999)",
])
def test_a_second_rip_ships_to_the_movie_folder_of_the_first(drive, shipped_as):
    drive.insert("feature")
    leave_the_queue()
    manifest.ledger_append({**manifest.ledger_find(FINGERPRINT), "shipped_as": shipped_as})

    drive.insert("extras")

    assert manifest.load(SLUG)["movie_folder"] == "Mr. Film (1999)"


def test_the_transcode_uses_the_movie_folder_of_the_first_rip(script, root, monkeypatch, capsys):
    """An agent can write the title of a film in more than one way."""
    stage = script("disc-transcode")
    data = manifest.new(SLUG, FINGERPRINT, "THE_MATRIX", disc.BLURAY)
    manifest.save({**data, "movie_folder": "Film - Part One (1999)"})
    (root / SLUG / "raw").mkdir()
    (root / SLUG / "raw" / "Gag Reel-other.mkv").write_bytes(b"")
    (root / SLUG / "plan.json").write_text(json.dumps({
        "title": "Film: Part One", "year": 1999, "items": [
            {"file": "a.mkv", "action": "extra", "new_name": "Gag Reel-other.mkv"}]}))
    monkeypatch.setattr(stage.probe, "ffprobe", lambda path: None)
    monkeypatch.setattr(stage, "_finish", lambda *args: 0)
    monkeypatch.setattr("sys.argv", ["disc-transcode", SLUG, "--dry-run"])

    stage.main()

    assert "transcoded/Film - Part One (1999)" in capsys.readouterr().out


def choose(drive, monkeypatch, *argv):
    monkeypatch.setattr(disc, "find_discs", lambda: [])
    monkeypatch.setattr("sys.argv", ["disc-rip", SLUG, "--titles", *argv])
    return drive.rip.main()


def test_the_rest_can_be_chosen_after_the_folder_is_gone(drive, monkeypatch):
    drive.insert(titles="feature")
    leave_the_queue()

    assert choose(drive, monkeypatch, "extras") == 0

    assert manifest.titles_left(FINGERPRINT) == "extras"


@pytest.mark.parametrize("first, gone, choice", [
    ("all", True, "extras"), ("feature", True, "feature"), ("feature", False, "extras"),
])
def test_a_choice_that_cannot_be_ripped_is_refused(drive, monkeypatch, first, gone, choice):
    drive.insert(first)
    if gone:
        leave_the_queue()

    with pytest.raises(SystemExit):
        choose(drive, monkeypatch, choice)

    assert manifest.overrides_load() == {}


def test_the_watcher_hands_over_a_disc_with_titles_left(drive, monkeypatch):
    drive.insert("feature")
    leave_the_queue()
    monkeypatch.setattr(config, "TITLES", "extras")
    drive.ejected.clear()
    drive.started.clear()

    drive.watch._check()

    assert drive.started == [True] and drive.ejected == []
    assert drive.run._disc_to_rip(set()) == SLUG


def test_the_watcher_says_why_it_ejects_a_disc_still_in_the_queue(drive, monkeypatch):
    drive.insert("feature")
    monkeypatch.setattr(config, "TITLES", "extras")
    drive.ejected.clear()
    drive.started.clear()

    drive.watch._check()

    assert drive.started == [] and drive.ejected == [MOUNT]
    assert "still in the queue" in drive.alerts[-1]
