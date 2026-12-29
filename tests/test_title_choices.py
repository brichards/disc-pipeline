"""disc-rip --titles feature or extras, for a disc whose titles you do not know."""

import plistlib
import subprocess
from pathlib import Path

import pytest

from discpipe import config, triage


def record(index, seconds, segment_map, chapters=0, audio=1):
    return {"index": index, "source_file": f"{index:05}.mpls", "segment_map": segment_map,
            "seconds": seconds, "chapters": chapters, "audio_tracks": audio,
            "subtitle_tracks": 0}


NOTICE = record(0, 341, "8", chapters=34, audio=0)
FEATURE = record(1, 10705, "75", chapters=40, audio=9)
COPY = record(2, 10705, "75", audio=9)
GAG_REEL = record(3, 300, "20")
DOCUMENTARY = record(4, 5400, "21", chapters=12)
SECOND_CUT = record(5, 10300, "75,76", chapters=38, audio=9)


def ripped(records, choice):
    return [r for r in records if r["index"] not in triage.skips(records, choice)]


@pytest.mark.parametrize("choice, expected", [
    ("all", [FEATURE, GAG_REEL, DOCUMENTARY]),
    ("feature", [FEATURE]),
    ("extras", [GAG_REEL, DOCUMENTARY]),
])
def test_each_choice_rips_its_titles(choice, expected):
    assert ripped([NOTICE, FEATURE, COPY, GAG_REEL, DOCUMENTARY], choice) == expected


@pytest.mark.parametrize("choice, expected", [
    ("all", [FEATURE, GAG_REEL, SECOND_CUT]), ("feature", []), ("extras", [GAG_REEL]),
])
def test_neither_of_two_cuts_is_called_the_feature_or_an_extra(choice, expected):
    assert ripped([FEATURE, GAG_REEL, SECOND_CUT], choice) == expected


@pytest.mark.parametrize("choice, expected", [("feature", []), ("extras", [GAG_REEL])])
def test_a_disc_of_only_extras_has_no_feature(choice, expected):
    assert ripped([NOTICE, GAG_REEL], choice) == expected


def test_a_setting_with_a_typo_stops_the_rip(monkeypatch):
    monkeypatch.setattr(config, "TITLES", "features")

    with pytest.raises(EnvironmentError, match="DISC_PIPELINE_TITLES is 'features'"):
        config.check_environment()


def test_the_watcher_gets_each_setting(script, root, monkeypatch, tmp_path):
    """launchd does not give a job the variables of your shell."""
    watch = script("disc-watch")
    monkeypatch.setattr(watch, "PLIST", tmp_path / "agent.plist")
    monkeypatch.setattr(watch.config, "NAS_ROOT", Path("/Volumes/Library"))
    monkeypatch.setattr(watch.config, "TITLES", "extras")
    monkeypatch.setattr(watch.subprocess, "run",
                        lambda argv, **kwargs: subprocess.CompletedProcess(argv, 0, "", ""))

    watch._install()

    agent = plistlib.loads((tmp_path / "agent.plist").read_bytes())
    settings = agent["EnvironmentVariables"]
    assert settings["DISC_PIPELINE_ROOT"] == str(root)
    assert settings["DISC_PIPELINE_NAS"] == "/Volumes/Library"
    assert settings["DISC_PIPELINE_TITLES"] == "extras"
