"""disc-cleanup is the only code here that deletes anything."""

import json
from argparse import Namespace

import pytest

from discpipe import manifest


def make_disc(root, slug="movie-abc123"):
    folder = root / slug
    folder.mkdir()
    (folder / "manifest.json").write_text(json.dumps({
        "slug": slug, "state": manifest.SHIPPED, "fingerprint": "f" * 64,
    }))
    return folder


def test_refuses_a_path_outside_the_queue_root(root, script, tmp_path):
    """Carries a manifest, so only the root check can refuse it."""
    cleanup = script("disc-cleanup")
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    (outside / "manifest.json").write_text("{}")

    refusal = cleanup._refuse(outside)

    assert refusal is not None
    assert "outside" in refusal


def test_refuses_the_queue_root_itself(root, script):
    cleanup = script("disc-cleanup")

    assert cleanup._refuse(root) is not None


def test_refuses_a_symlink_pointing_out_of_the_root(root, script, tmp_path):
    """resolve() follows the link, so the target is what gets checked."""
    cleanup = script("disc-cleanup")
    library = tmp_path / "library"
    library.mkdir()
    (library / "manifest.json").write_text("{}")
    escape = root / "looks-local"
    escape.symlink_to(library)

    refusal = cleanup._refuse(escape)

    assert refusal is not None
    assert "outside" in refusal


def test_refuses_a_directory_the_pipeline_did_not_build(root, script):
    cleanup = script("disc-cleanup")
    stranger = root / "someone-elses-folder"
    stranger.mkdir()

    assert cleanup._refuse(stranger) is not None


def test_allows_a_disc_folder_and_its_contents(root, script):
    cleanup = script("disc-cleanup")
    folder = make_disc(root)
    raw = folder / "raw"
    raw.mkdir()

    assert cleanup._refuse(folder) is None
    assert cleanup._refuse(raw) is None


def test_delete_refuses_rather_than_raising(root, script, tmp_path):
    """A refusal returns zero bytes freed and leaves the path alone."""
    cleanup = script("disc-cleanup")
    outside = tmp_path / "precious"
    outside.mkdir()
    (outside / "file.mkv").write_bytes(b"x" * 10)

    assert cleanup._delete(outside, 10) == 0
    assert outside.exists()


def test_a_folder_that_will_not_delete_goes_back_to_shipped(root, script,
                                                            monkeypatch):
    """"done" must never describe a disc whose folder is still on disk."""
    cleanup = script("disc-cleanup")
    folder = make_disc(root)
    data = manifest.load(folder.name)
    nas = root / "nas"
    nas.mkdir()
    entry = {
        "name": folder.name, "slug": folder.name, "root": folder,
        "source": folder / "raw", "transcoded": folder / "transcoded",
        "destination": nas, "manifest": data, "auto_applied": False,
    }

    monkeypatch.setattr(cleanup, "_ask", lambda question: True)
    monkeypatch.setattr(cleanup, "_delete", lambda path, size: 0)

    class Args:
        dry_run = False

    freed = cleanup._offer_remainder(entry, Args())

    assert freed == 0
    assert manifest.load(folder.name)["state"] == manifest.SHIPPED


@pytest.fixture
def offer(root, script, monkeypatch):
    """Offer a source rip of 1080p extras and a film, and answer yes."""
    def run(film):
        cleanup = script("disc-cleanup")
        folder = make_disc(root)
        raw = folder / "raw"
        raw.mkdir()
        probes = {f"Extra {n}-featurette.mkv": {"height": 1080} for n in range(4)}
        probes["Movie (2001).mkv"] = film
        for name in probes:
            (raw / name).write_bytes(b"x")
        monkeypatch.setattr(cleanup.probe, "ffprobe", lambda path: probes[path.name])
        monkeypatch.setattr(cleanup, "_ask", lambda question: True)
        entry = {"source": raw, "manifest": manifest.load(folder.name)}
        cleanup._offer_source(entry, Namespace(dry_run=False))
        return raw
    return run


@pytest.mark.parametrize("film", [{"height": 2160}, {"height": None}, None])
def test_keeps_only_the_files_that_are_or_can_be_4k(offer, film):
    assert [one.name for one in offer(film).iterdir()] == ["Movie (2001).mkv"]


def test_deletes_a_1080p_source(offer):
    assert not offer({"height": 1080}).exists()


@pytest.mark.parametrize("left, deleted", [([], True), (["Movie (2001).mkv"], False)])
def test_deletes_the_disc_folder_once_no_source_file_is_left(root, script, monkeypatch,
                                                            left, deleted):
    cleanup = script("disc-cleanup")
    folder = make_disc(root)
    (folder / "raw").mkdir()
    for name in left:
        (folder / "raw" / name).write_bytes(b"x")
    entry = {
        "name": folder.name, "slug": folder.name, "root": folder,
        "source": folder / "raw", "transcoded": folder / "transcoded",
        "destination": root / "nas", "manifest": manifest.load(folder.name),
    }
    monkeypatch.setattr(cleanup, "_ask", lambda question: True)

    cleanup._consider(entry, Namespace(dry_run=False, verify_only=False))

    assert folder.exists() is not deleted
