"""A TV disc goes through the stages into the folder of its show."""

import pytest

from discpipe import config, manifest, plan as planlib

SLUG = "firefly-abc123"


@pytest.fixture
def disc(root, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "NAS_TV", tmp_path / "nas" / "TV Shows")
    monkeypatch.setattr(config, "NAS_MOVIES", tmp_path / "nas" / "Movies")
    (config.NAS_TV / "Firefly").mkdir(parents=True)
    (root / SLUG / "raw").mkdir(parents=True)
    manifest.save(manifest.new(SLUG, "fp", "FIREFLY", "bluray"))

    def build(*items):
        plan = {"title": "Firefly: The Series", "media_type": "tv", "items": [
            {"file": f"{n}.mkv", "action": action, "new_name": name, "confidence": "high",
             "evidence": "", "decision": "accept"}
            for n, (action, name) in enumerate(items)]}
        for item in plan["items"]:
            (root / SLUG / "raw" / item["file"]).write_bytes(b"x")
        planlib.save(plan, root / SLUG)
        return plan
    return build


def keepers(plan):
    from pathlib import Path
    return [{"action": i["action"], "path": Path(i["new_name"])} for i in plan["items"]]


@pytest.mark.parametrize("items, folder", [
    ([("episode", "Firefly - s01e01.mkv")], "Firefly"),
    ([("extra", "Gag Reel-other.mkv"), ("episode", "Firefly - s01e01.mkv")], "Firefly"),
    ([("extra", "Gag Reel-other.mkv")], "Firefly - The Series"),
])
def test_the_output_goes_into_the_folder_of_the_show(disc, script, items, folder):
    plan = disc(*items)

    assert script("disc-transcode")._folder(keepers(plan), plan, SLUG) == folder


def test_apply_renames_an_episode(disc, script, root, monkeypatch):
    disc(("episode", "Firefly - s01e01.mkv"))
    monkeypatch.setattr("sys.argv", ["disc-apply", SLUG, "--auto"])

    script("disc-apply").main()

    assert (root / SLUG / "raw" / "Firefly - s01e01.mkv").exists()


@pytest.fixture
def ship(disc, script, root, monkeypatch):
    """Run disc-ship up to the copy, and give the destination that it would use."""
    stage = script("disc-ship")
    plan = disc(("episode", "Firefly - s01e01-e02.mkv"))
    plan["items"][0]["transcode"] = {"status": "done"}
    planlib.save(plan, root / SLUG)
    out = root / SLUG / "transcoded" / "Firefly"
    out.mkdir(parents=True)
    (out / "Firefly - s01e01-e02.mkv").write_bytes(b"x")
    monkeypatch.setattr(stage.ship, "ensure_mounted", lambda path: path)
    monkeypatch.setattr(stage.notify, "alert", lambda title, message: None)
    sent = []
    monkeypatch.setattr(stage, "_ship", lambda *args: sent.append(args[5]) or 0)

    def run(*argv):
        monkeypatch.setattr("sys.argv", ["disc-ship", SLUG, *argv])
        stage.main()
        return sent
    return run


def test_a_show_ships_to_the_tv_library(ship):
    assert ship() == [config.NAS_TV / "Firefly"]


@pytest.mark.parametrize("name", [
    "Firefly - s01e01.m4v", "Firefly - s01e02 - The Train Job.mkv",
    "Season 01/Firefly - S01E02.mp4"])
def test_an_episode_that_the_library_has_under_another_name_holds_the_disc(ship, name):
    path = config.NAS_TV / "Firefly" / name
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(b"x")

    with pytest.raises(SystemExit):
        ship()
    assert manifest.load(SLUG)["state"] == manifest.HELD

    assert ship("--force") == [config.NAS_TV / "Firefly"]


@pytest.mark.parametrize("name", [
    "Firefly - s01e03.m4v", "Firefly - s02e01.mkv",
    "Firefly - s01e01 - Commentary-behindthescenes.mkv"])
def test_other_files_of_the_show_do_not_hold_the_disc(ship, name):
    (config.NAS_TV / "Firefly" / name).write_bytes(b"x")

    assert ship() == [config.NAS_TV / "Firefly"]
