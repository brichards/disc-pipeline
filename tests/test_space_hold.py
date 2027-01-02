"""A retry of a disc held for space rips the titles from its first scan.

The drainer retries a space hold every 10 minutes. Each retry did a full
MakeMKV scan again, of a disc that the first run scanned.
"""

from argparse import Namespace
from dataclasses import replace

import pytest

from discpipe import disc, makemkv, manifest

GB = 1000**3
SOUND = [makemkv.Stream(kind="Audio")]
FEATURE = makemkv.Title(index=0, seconds=6600, duration="1:50:00", size_bytes=40 * GB,
                        source_file="00800.mpls", segment_map="1",
                        output_name="Vantage Point-00.mkv", streams=SOUND)
DECOYS = [makemkv.Title(index=i, seconds=6600, duration="1:50:00", size_bytes=40 * GB,
                        source_file=f"0080{i}.mpls", segment_map=str(i),
                        output_name=f"Vantage Point-0{i}.mkv", streams=SOUND)
          for i in range(3)]


@pytest.fixture
def rip(script, root, monkeypatch, tmp_path):
    rip = script("disc-rip")
    rip.scans, rip.ripped, rip.space, rip.titles = 0, [], 20 * GB, [FEATURE]

    def scan(drive, min_length):
        rip.scans += 1
        return makemkv.DiscInfo(titles=rip.titles), "scan"

    def rip_title(drive, index, raw_dir, min_length, on_percent=None):
        rip.ripped.append(index)
        return 1, [], ""

    monkeypatch.setattr(rip.disc, "fingerprint", lambda mount, kind: "fp-vantage")
    monkeypatch.setattr(rip.disc, "available_bytes", lambda path: rip.space)
    monkeypatch.setattr(rip.makemkv, "scan", scan)
    monkeypatch.setattr(rip.makemkv, "rip", rip_title)
    monkeypatch.setattr(rip.notify, "alert", lambda title, message: None)
    rip.drive = [(tmp_path / "VANTAGE_POINT", disc.BLURAY)]
    return rip


def run(rip, redo=False, titles=None, dry_run=False):
    args = Namespace(disc=0, force=False, dry_run=dry_run, redo=redo, no_eject=True,
                     wait=False, titles=titles)
    return rip._run(args, rip.drive)


def test_a_disc_still_short_of_space_is_not_scanned_again(rip, root):
    assert run(rip) == 1
    assert run(rip) == 1

    assert rip.scans == 1
    data = manifest.load("vantage-point-fp-van")
    assert data["state"] == manifest.HELD and data["held_retryable"]


def test_a_retry_shows_the_playlist_of_each_title(rip, capsys):
    run(rip)
    capsys.readouterr()

    run(rip)

    assert FEATURE.source_file in capsys.readouterr().out


def test_once_the_space_is_there_the_stored_titles_are_ripped(rip):
    run(rip)
    rip.space = 200 * GB

    run(rip)

    assert rip.scans == 1
    assert rip.ripped == [FEATURE.index]


@pytest.fixture
def decoy(rip, monkeypatch):
    rip.titles = DECOYS
    monkeypatch.setattr(rip.triage, "summarize", lambda titles, minimum: {
        "titles_seen": 3, "titles_over_minimum": 3, "longest_seconds": 6600,
        "decoy_cluster_size": 3, "obfuscated": True, "segment_order_consistency": 0.5,
        "classifications": {}})
    return rip


@pytest.mark.parametrize("choice", ["all", "feature", "extras"])
def test_a_decoy_disc_is_held_until_a_playlist_is_chosen(decoy, choice):
    decoy.space = 200 * GB

    assert run(decoy, titles=choice) == 1

    assert decoy.ripped == []
    assert "near-identical" in manifest.load("vantage-point-fp-van")["held_reason"]


def test_a_decoy_disc_rips_only_its_override_from_the_stored_titles(decoy):
    """Hitman's Bodyguard: 202 near-identical titles, one of them correct."""
    rip = decoy
    manifest.overrides_set("fp-vantage", ["00801.mpls"], note="test")
    run(rip)
    rip.space = 200 * GB

    run(rip)

    assert rip.scans == 1
    assert rip.ripped == [1]


@pytest.mark.parametrize("titles, ripped", [("1", [1]), ("00801.mpls", [1]),
                                            ("0, 2", [0, 2])])
def test_only_the_chosen_titles_need_space(rip, titles, ripped):
    """The Matrix Reloaded: the feature is listed three times, too few for a decoy disc."""
    rip.titles = DECOYS
    run(rip)
    rip.space = 100 * GB

    run(rip, titles=titles)

    assert rip.scans == 1
    assert rip.ripped == ripped


@pytest.mark.parametrize("titles, ripped", [(None, [0]), ("1", [1])])
def test_a_repeated_title_is_ripped_one_time(rip, titles, ripped):
    rip.titles = [replace(FEATURE, chapters=18),
                  replace(FEATURE, index=1, source_file="00001.m2ts",
                          output_name="Vantage Point-01.mkv")]
    rip.space = 60 * GB

    run(rip, titles=titles)

    assert rip.ripped == ripped


NOTICE = replace(FEATURE, index=1, seconds=340, source_file="00055.mpls", segment_map="4",
                 output_name="Vantage Point-01.mkv", streams=[])


@pytest.mark.parametrize("titles, ripped", [(None, [0]), ("1", [1])])
def test_a_title_with_no_audio_is_ripped_only_when_chosen(rip, titles, ripped):
    rip.titles = [FEATURE, NOTICE]
    rip.space = 200 * GB

    run(rip, titles=titles)

    assert rip.ripped == ripped


EXTRA = replace(FEATURE, index=2, seconds=900, size_bytes=1 * GB, source_file="00100.mpls",
                segment_map="9", output_name="Vantage Point-02.mkv")


@pytest.mark.parametrize("choice, ripped", [("feature", [0]), ("extras", [2]), ("all", [0, 2])])
def test_a_retry_keeps_the_choice(rip, choice, ripped):
    rip.titles = [FEATURE, NOTICE, EXTRA]
    rip.space = 0
    run(rip, titles=choice)
    rip.space = 200 * GB

    run(rip)

    assert rip.ripped == ripped


def test_the_setting_applies_to_a_disc_with_no_recorded_choice(rip, monkeypatch):
    monkeypatch.setattr(rip.config, "TITLES", "feature")
    rip.titles = [FEATURE, EXTRA]
    rip.space = 200 * GB

    run(rip)

    assert rip.ripped == [0]


def test_a_recorded_choice_overrides_the_setting(rip, monkeypatch):
    monkeypatch.setattr(rip.config, "TITLES", "feature")
    rip.titles = [FEATURE, EXTRA]
    rip.space = 0
    run(rip, titles="extras")
    rip.space = 200 * GB

    run(rip)

    assert rip.ripped == [2]


def test_a_new_choice_replaces_the_recorded_one(rip):
    rip.titles = [FEATURE, EXTRA]
    rip.space = 0
    run(rip, titles="feature")
    rip.space = 200 * GB

    run(rip, titles="all")

    assert rip.ripped == [0, 2]


def test_a_disc_with_no_title_to_rip_is_held(rip):
    """With no title to rip, disc-rip said that the disc was already ripped."""
    rip.titles = [NOTICE]

    assert run(rip) == 1

    assert manifest.load("vantage-point-fp-van")["state"] == manifest.HELD
    assert manifest.ledger_find("fp-vantage") is None


def test_a_retry_rips_the_chosen_title_after_makemkv_renumbers_it(rip):
    rip.titles = DECOYS
    run(rip, titles="2")
    rip.titles = [replace(DECOYS[2], index=0), replace(DECOYS[0], index=2)]
    rip.space = 200 * GB

    run(rip, redo=True)

    assert rip.ripped == [0]


def test_a_title_that_is_not_on_the_disc_is_refused(rip):
    rip.titles = DECOYS

    with pytest.raises(SystemExit):
        run(rip, titles="0,9")

    assert rip.ripped == []
    assert manifest.overrides_load() == {}


def test_a_dvd_title_is_chosen_by_its_number(rip):
    """A DVD title has no playlist."""
    rip.titles = [replace(t, source_file="") for t in DECOYS]
    rip.space = 60 * GB

    run(rip, titles="1")

    assert rip.ripped == [1]


@pytest.mark.parametrize("flag", [{"redo": True}, {"dry_run": True}])
def test_a_flag_that_changes_the_rip_scans_again(rip, flag):
    run(rip)

    run(rip, **flag)

    assert rip.scans == 2


def test_a_later_hold_for_a_different_reason_still_gets_a_scan(rip):
    run(rip)
    rip.space = 200 * GB
    run(rip)

    run(rip)

    assert rip.scans == 2


def test_the_manifest_has_the_hash_for_a_database_lookup(rip, monkeypatch):
    """Only a disc in the drive has the file sizes that the hash needs."""
    monkeypatch.setattr(rip.disc, "content_hash", lambda mount, kind: "6AD8")

    run(rip)

    assert manifest.load("vantage-point-fp-van")["content_hash"] == "6AD8"
