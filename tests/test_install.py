"""disc-install sets up a new Mac, and a second run changes nothing by itself."""

import subprocess

import pytest

from discpipe import config

QUESTIONS = 4


@pytest.fixture
def install(script, monkeypatch, tmp_path):
    """Run disc-install in a new home folder, and record what it runs."""
    stage = script("disc-install")
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("SHELL", "/bin/zsh")
    for name in config.DEFAULTS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(config, "FILE", home / ".config" / "disc-pipeline" / "config.env")
    monkeypatch.setattr(config, "LEDGER", home / "ledger.jsonl")
    monkeypatch.setattr(config, "MAKEMKVCON", home)
    monkeypatch.setattr("sys.argv", ["disc-install"])
    stage.home = home
    stage.absent = {"disc-run"}
    stage.ran = []
    monkeypatch.setattr(stage.shutil, "which", lambda tool:
                        None if tool in stage.absent else f"/opt/homebrew/bin/{tool}")
    monkeypatch.setattr(stage.subprocess, "run", lambda command, **kwargs:
                        stage.ran.append(command) or subprocess.CompletedProcess(command, 0))

    def run(*answers):
        left = list(answers)

        def reply(question):
            if not left:
                raise EOFError
            return left.pop(0)
        monkeypatch.setattr("builtins.input", reply)
        monkeypatch.setattr(config, "SETTINGS",
                            {**config.DEFAULTS, **config.read_file(config.FILE)})
        code = stage.main()
        assert left == []
        return code
    stage.run_with = run
    return stage


def keep_settings():
    return [""] * QUESTIONS


def test_a_new_mac_gets_its_settings(install, monkeypatch, tmp_path):
    rips = tmp_path / "Big Disk" / "Rips"
    rips.mkdir(parents=True)
    monkeypatch.chdir(rips)

    assert install.run_with("", "/Volumes/Library/Films", "", "bad", "extras", "y", "y") == 0

    assert config.read_file(config.FILE) == {
        "DISC_PIPELINE_ROOT": str(rips), "DISC_PIPELINE_MOVIES": "/Volumes/Library/Films",
        "DISC_PIPELINE_TV": "/Volumes/Library/TV Shows",
        "DISC_PIPELINE_TITLES": "extras"}
    assert (rips / "config.env").resolve() == config.FILE.resolve()
    assert install.ran == [[str(install.BIN / "disc-watch"), "--install"]]


def test_a_tv_folder_on_its_own_drive_stays_there(install, monkeypatch):
    monkeypatch.setitem(config.DEFAULTS, "DISC_PIPELINE_TV", "/Volumes/Two/TV")

    install.run_with("", "/Volumes/Three/Movies", "", "", "n", "n")

    assert config.read_file(config.FILE)["DISC_PIPELINE_TV"] == "/Volumes/Two/TV"


def test_the_home_folder_and_the_project_are_not_work_folders(install, monkeypatch):
    for folder in (install.home, install.BIN):
        monkeypatch.chdir(folder)
        assert install._default_root() == "~/Movies/Rips"


def test_a_queue_from_before_the_config_file_stays_in_use(install, monkeypatch, tmp_path):
    config.LEDGER.write_text("")
    monkeypatch.chdir(tmp_path)

    assert install._default_root() == "~/Movies/Rips"


def test_a_second_run_changes_nothing(install, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    install.run_with(*keep_settings(), "y", "n")
    with open(config.FILE, "a") as fh:
        fh.write("# my note\n")
    before = config.FILE.read_text(), (install.home / ".zshrc").read_text()
    monkeypatch.chdir(install.home)

    assert install.run_with(*keep_settings(), "n") == 0

    assert (config.FILE.read_text(), (install.home / ".zshrc").read_text()) == before


def test_one_answer_installs_all_the_missing_tools(install):
    install.absent |= {"HandBrakeCLI", "claude", "transcode-video.rb"}

    install.run_with("y", *keep_settings(), "n", "n")

    assert install.ran[:2] == [["brew", "install", "handbrake"],
                               ["brew", "install", "--cask", "claude-code"]]
    assert install.ran[-1] == ["chmod", "+x", "/opt/homebrew/bin/transcode-video.rb"]


@pytest.mark.parametrize("absent, answers", [
    ({"ffmpeg"}, ["n"]),
    ({"ffmpeg", "brew"}, []),
])
def test_nothing_is_installed_without_a_yes_or_homebrew(install, absent, answers):
    install.absent |= absent

    install.run_with(*answers, *keep_settings(), "n", "n")

    assert install.ran == []


@pytest.mark.parametrize("shell, existing, expected", [
    ("/bin/zsh", [], ".zshrc"),
    ("/bin/bash", [], ".bash_profile"),
    ("/bin/bash", [".profile"], ".profile"),
    ("/usr/local/bin/fish", [], ".config/fish/config.fish"),
])
def test_the_path_goes_into_the_config_file_of_the_shell(install, monkeypatch, shell,
                                                         existing, expected):
    monkeypatch.setenv("SHELL", shell)
    for name in existing:
        (install.home / name).write_text("alias ll='ls -l'")

    install.run_with(*keep_settings(), "y", "n")

    lines = (install.home / expected).read_text().splitlines()
    assert len(lines) == len(existing) + 1
    assert str(install.BIN) in lines[-1]


def test_a_file_of_the_person_is_not_replaced_by_the_link(install, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config.env").write_text("mine")

    install.run_with(*keep_settings(), "n", "n")

    assert (tmp_path / "config.env").read_text() == "mine"


def test_check_changes_nothing(install, monkeypatch):
    install.absent.add("ffmpeg")
    monkeypatch.setattr("sys.argv", ["disc-install", "--check"])

    assert install.run_with() == 1
    assert list(install.home.iterdir()) == [] and install.ran == []
