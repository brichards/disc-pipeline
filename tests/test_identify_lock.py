"""Two sessions, or a session and a person, must not identify one disc twice."""

import pytest

from discpipe import locks, manifest

SLUG = "the-matrix-abc123"


@pytest.fixture
def identify(script, root, monkeypatch):
    stage = script("disc-identify")
    manifest.save(manifest.new(SLUG, "fp", "THE_MATRIX", "bluray"))
    (root / SLUG / "raw").mkdir()
    (root / SLUG / "raw" / "a.mkv").write_bytes(b"")
    stage.asked = []

    def run(prompt, **kwargs):
        stage.asked.append(locks.is_free(locks.AGENT))
        return {"items": []}, "", None

    monkeypatch.setattr(stage.shutil, "which", lambda tool: tool)
    monkeypatch.setattr(stage.claude, "available", lambda: True)
    monkeypatch.setattr(stage.claude, "run", run)
    monkeypatch.setattr(stage.evidence.probe, "ffprobe", lambda path: None)
    monkeypatch.setattr("sys.argv", ["disc-identify", SLUG])
    return stage


def test_the_agent_lock_is_held_while_the_agent_runs(identify):
    identify.main()

    assert identify.asked == [False]


def test_a_second_run_steps_aside(identify):
    with locks.hold(locks.AGENT):
        assert identify.main() == 0

    assert identify.asked == []
