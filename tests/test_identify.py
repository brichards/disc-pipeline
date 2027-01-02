"""disc-identify runs one agent at a time, and holds a disc with a bad plan.

Two sessions, or a session and a person, must not identify one disc twice.
"""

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
        return {"title": "The Matrix", "items": [
            {"file": "a.mkv", "action": "unknown", "confidence": "low",
             "evidence": ""}]}, "", None

    monkeypatch.setattr(stage.shutil, "which", lambda tool: tool)
    monkeypatch.setattr(stage.claude, "available", lambda: True)
    monkeypatch.setattr(stage.claude, "run", run)
    monkeypatch.setattr(stage.evidence, "gather",
                        lambda *args, **kwargs: [{"file": "a.mkv"}])
    monkeypatch.setattr("sys.argv", ["disc-identify", SLUG])
    return stage


def test_the_agent_lock_is_held_while_the_agent_runs(identify):
    identify.main()

    assert identify.asked == [False]


def test_the_agent_gets_the_shows_of_the_library(identify, tv_library, monkeypatch):
    (tv_library / "Daniel Tigers Neighborhood").mkdir()
    prompts = []
    run = identify.claude.run
    monkeypatch.setattr(identify.claude, "run",
                        lambda prompt, **kwargs: prompts.append(prompt) or run(prompt))

    identify.main()

    assert "- Daniel Tigers Neighborhood\n" in prompts[0]


def test_the_agent_gets_the_names_of_the_database(identify, monkeypatch):
    known = {"title": "The Matrix", "year": "1999", "tv": False, "release": "4K", "names": {
        "a.mkv": {"type": "Extra", "title": "Bullet Time", "season": None, "episode": None}}}
    monkeypatch.setattr(identify.discdb, "find_disc", lambda data: known)
    prompts = []
    run = identify.claude.run
    monkeypatch.setattr(identify.claude, "run",
                        lambda prompt, **kwargs: prompts.append(prompt) or run(prompt))

    identify.main()

    assert "- a.mkv: Bullet Time (Extra)" in prompts[0]


def test_a_second_run_steps_aside(identify):
    with locks.hold(locks.AGENT):
        assert identify.main() == 0

    assert identify.asked == []


def test_a_plan_that_cannot_be_used_holds_the_disc(identify, root, monkeypatch):
    monkeypatch.setattr(identify.evidence, "gather",
                        lambda *args, **kwargs: [{"file": "b.mkv"}])
    monkeypatch.setattr(identify.notify, "alert", lambda title, message: None)

    with pytest.raises(SystemExit):
        identify.main()

    data = manifest.load(SLUG)
    assert (data["state"], data["held_retryable"]) == (manifest.HELD, False)
    assert not (root / SLUG / "plan.json").exists()
