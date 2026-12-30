"""Each command and the watcher read the same settings."""

import os
import plistlib
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parent.parent


@pytest.fixture
def setting(tmp_path):
    """Read one value from discpipe.config in a new process with this config file."""
    def read(name, text, **environment):
        path = tmp_path / ".config" / "disc-pipeline" / "config.env"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        result = subprocess.run(
            [sys.executable, "-c", f"from discpipe import config; print(config.{name})"],
            cwd=PROJECT, capture_output=True, text=True, check=True,
            env={"PATH": os.environ["PATH"], "HOME": str(tmp_path), **environment})
        return result.stdout.strip()
    return read


@pytest.mark.parametrize("line, expected", [
    ("", "/Volumes/Media/TV Shows"),
    ("DISC_PIPELINE_TV=/Volumes/Big Disk/TV", "/Volumes/Big Disk/TV"),
    ('DISC_PIPELINE_TV="/Volumes/TV"', "/Volumes/TV"),
])
def test_a_setting_comes_from_the_config_file(setting, line, expected):
    assert setting("TV", f"# The library\n\n{line}\n") == expected


def test_the_environment_overrides_the_config_file(setting):
    assert setting("TITLES", "DISC_PIPELINE_TITLES=extras",
                   DISC_PIPELINE_TITLES="feature") == "feature"


def test_the_work_folder_can_be_in_the_home_folder(setting, tmp_path):
    assert setting("ROOT", "DISC_PIPELINE_ROOT=~/Rips") == str(tmp_path / "Rips")


def test_the_watcher_keeps_no_copy_of_a_setting(script, root, monkeypatch, tmp_path):
    """A copy in the LaunchAgent would override the config file."""
    watch = script("disc-watch")
    monkeypatch.setattr(watch, "PLIST", tmp_path / "agent.plist")
    monkeypatch.setattr(watch.subprocess, "run",
                        lambda argv, **kwargs: subprocess.CompletedProcess(argv, 0, "", ""))

    watch._install()

    agent = plistlib.loads((tmp_path / "agent.plist").read_bytes())
    assert list(agent["EnvironmentVariables"]) == ["PATH"]
