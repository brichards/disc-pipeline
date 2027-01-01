"""A disc with a damaged title is cleaned, inserted again, and ripped for that title."""

import shutil
from argparse import Namespace
from pathlib import Path

import pytest

from discpipe import config, disc, makemkv, manifest
from discpipe.verify import Check

SLUG = "the-matrix-abc123"
OTHER_COPY = "the-matrix-ffffff"
SOUND = [makemkv.Stream(kind="Audio")]
TITLES = [
    makemkv.Title(index=0, seconds=8160, duration="2:16:00", source_file="00800.mpls",
                  segment_map="1", output_name="The Matrix-00.mkv", streams=SOUND),
    makemkv.Title(index=1, seconds=900, duration="0:15:00", source_file="00100.mpls",
                  segment_map="2", output_name="The Matrix-01.mkv", streams=SOUND),
]
MOUNT = Path("/Volumes/THE_MATRIX")


@pytest.fixture
def drive(script, root, monkeypatch):
    """A drive whose disc has a scratch on title 0 until it is clean."""
    drive = Namespace(rip=script("disc-rip"), verify=script("disc-verify"),
                      run=script("disc-run"), watch=script("disc-watch"),
                      fingerprint="abc123def456", inserted=True, scratched=True,
                      ripped=[], ejected=0, seen=set())

    def rip_title(number, index, raw_dir, min_length, on_percent=None):
        drive.ripped.append(index)
        output = raw_dir / TITLES[index].output_name
        assert not output.exists()
        bad = drive.scratched and index == 0
        output.write_bytes(b"bad" if bad else b"good")
        return 0, ["read error"] if bad else [], ""

    def eject(mount):
        drive.ejected += 1
        drive.inserted = False
        return True, ""

    monkeypatch.setattr(disc, "find_discs",
                        lambda: [(MOUNT, disc.BLURAY)] if drive.inserted else [])
    monkeypatch.setattr(disc, "fingerprint", lambda mount, kind: drive.fingerprint)
    monkeypatch.setattr(disc, "eject", eject)
    monkeypatch.setattr(disc, "available_bytes", lambda path: 10**12)
    monkeypatch.setattr(makemkv, "scan", lambda number, min_length: (
        makemkv.DiscInfo(titles=TITLES), "scan"))
    monkeypatch.setattr(makemkv, "rip", rip_title)
    monkeypatch.setattr(config, "check_environment", lambda: None)
    monkeypatch.setattr(drive.rip, "_duration_matches", lambda path, seconds, kind: True)
    monkeypatch.setattr(drive.rip.notify, "alert", lambda title, message: None)
    monkeypatch.setattr(drive.verify.verify, "decode", lambda path: (
        Check([], [], True) if path.read_bytes() == b"good"
        else Check(["damaged"], [6046], path.read_bytes() == b"bad")))

    def command(stage, *argv):
        monkeypatch.setattr("sys.argv", [stage.__name__, *argv])
        return stage.main()

    def insert(scratched=False, fingerprint=None):
        drive.next_pass()
        drive.inserted, drive.scratched = True, scratched
        drive.fingerprint = fingerprint or drive.fingerprint
        drive.ripped.clear()

    drive.command = command
    drive.insert = insert
    drive.next_pass = lambda: drive.run._disc_to_rip(drive.seen)
    return drive


@pytest.fixture
def damaged(drive):
    drive.next_pass()
    drive.command(drive.rip, SLUG)
    assert drive.command(drive.verify, SLUG) == 1
    assert manifest.load(SLUG)["state"] == manifest.HELD
    return drive


def test_the_cleaned_disc_is_ripped_for_its_damaged_title_only(damaged):
    damaged.insert()

    assert damaged.next_pass() == SLUG
    damaged.command(damaged.rip, SLUG)

    assert damaged.ripped == [0]
    data = manifest.load(SLUG)
    assert data["state"] == manifest.RIPPED
    assert damaged.run._next_action(data)[0] == "disc-identify"
    assert manifest.ledger_find(data["fingerprint"])["ripped"] == "all"


def test_the_watcher_keeps_the_cleaned_disc_in_the_drive(damaged):
    damaged.insert()
    before = damaged.ejected

    damaged.watch._check()

    assert damaged.ejected == before


def test_a_disc_that_stays_in_the_drive_is_not_tried_again(damaged):
    damaged.insert(scratched=True)
    assert damaged.next_pass() == SLUG

    assert damaged.next_pass() is None


def test_a_disc_that_is_still_damaged_is_held_again(damaged):
    damaged.insert(scratched=True)
    damaged.command(damaged.rip, SLUG)

    assert damaged.command(damaged.verify, SLUG) == 1

    damaged.insert()
    assert damaged.next_pass() == SLUG


def test_a_different_disc_starts_a_new_rip(damaged):
    damaged.insert(fingerprint="ffffff000000")

    assert damaged.next_pass() == OTHER_COPY
    damaged.command(damaged.rip, OTHER_COPY)

    assert damaged.ripped == [0, 1]
    assert manifest.load(SLUG)["state"] == manifest.HELD


def test_a_copy_starts_a_new_rip_after_the_folder_is_deleted(damaged):
    shutil.rmtree(config.ROOT / SLUG)
    damaged.insert()

    assert damaged.next_pass() == SLUG
    damaged.command(damaged.rip, SLUG)

    assert damaged.ripped == [0, 1]


def test_the_new_rip_keeps_the_choice_of_the_first(drive, monkeypatch):
    monkeypatch.setattr(config, "TITLES", "feature")
    drive.command(drive.rip, SLUG)
    drive.command(drive.verify, SLUG)
    monkeypatch.setattr(config, "TITLES", "extras")
    drive.insert()

    drive.command(drive.rip, SLUG)

    assert drive.ripped == [0]


def test_damage_found_after_the_disc_is_in_the_ledger(drive):
    """disc-verify --all also decodes the titles that had no read errors."""
    drive.scratched = False
    drive.command(drive.rip, SLUG)
    (config.ROOT / SLUG / "raw" / TITLES[1].output_name).write_bytes(b"bad")
    assert drive.command(drive.verify, SLUG, "--all") == 1
    drive.insert()

    assert drive.next_pass() == SLUG
    drive.command(drive.rip, SLUG)

    assert drive.ripped == [1]


def test_read_errors_with_no_damage_put_the_disc_in_the_ledger(drive, monkeypatch):
    monkeypatch.setattr(drive.verify.verify, "decode", lambda path: Check([], [], True))
    drive.command(drive.rip, SLUG)
    assert manifest.ledger_find(drive.fingerprint) is None

    assert drive.command(drive.verify, SLUG) == 0

    assert manifest.ledger_find(drive.fingerprint)["ripped"] == "all"


def test_accepted_damage_goes_on_to_the_next_stage(damaged, script):
    assert damaged.command(damaged.verify, SLUG, "--force") == 0

    data = manifest.load(SLUG)
    assert damaged.run._next_action(data)[0] == "disc-identify"
    assert manifest.ledger_find(data["fingerprint"])["ripped"] == "all"
    row, = script("disc-status")._rows()
    assert row["details"][-1] == "Damage accepted: title 0, around 1:40:46"


def test_a_file_that_cannot_be_decoded_to_its_end_is_not_accepted(drive, script):
    drive.command(drive.rip, SLUG)
    (config.ROOT / SLUG / "raw" / TITLES[0].output_name).write_bytes(b"cut")
    drive.command(drive.verify, SLUG)

    drive.command(drive.verify, SLUG, "--force")

    assert manifest.load(SLUG)["state"] == manifest.HELD


def test_damage_shows_where_it_is_and_what_to_do(damaged, script):
    row, = script("disc-status")._rows()

    assert row["details"] == [
        "Held: Damaged: title 0, around 1:40:46",
        "Clean the disc and insert it again",
        f"To keep the damage: disc-verify {SLUG} --force",
    ]


def test_a_new_rip_does_not_check_the_good_titles_again(drive, monkeypatch):
    """Title 0 has read errors but no damage, and title 1 is damaged."""
    checked = []

    def decode(path):
        checked.append(path.name)
        good = path.name == TITLES[0].output_name
        return Check([], [], True) if good else Check(["damaged"], [5], True)
    monkeypatch.setattr(drive.verify.verify, "decode", decode)
    drive.command(drive.rip, SLUG)
    assert drive.command(drive.verify, SLUG, "--all") == 1
    drive.insert()
    drive.command(drive.rip, SLUG)
    checked.clear()

    drive.command(drive.verify, SLUG)

    assert checked == []
    assert drive.run._next_action(manifest.load(SLUG))[0] == "disc-identify"


def test_accepted_damage_stays_accepted_after_a_new_rip_of_another_title(damaged):
    damaged.command(damaged.verify, SLUG, "--force")
    data = manifest.load(SLUG)
    data["titles"][1]["rip"] = {"status": "failed", "exit_code": 1}
    manifest.hold(data, "1 title(s) failed: 1", stage="rip")
    damaged.insert()

    damaged.command(damaged.rip, SLUG)
    damaged.command(damaged.verify, SLUG)

    assert damaged.ripped == [1]
    data = manifest.load(SLUG)
    assert damaged.run._next_action(data)[0] == "disc-identify"
    assert manifest.accepted_damage(data)
