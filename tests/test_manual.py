"""A person names each title, and the plan needs no second review."""

import pytest

from discpipe import agent, locks, manifest, manual, plan as planlib

SLUG = "the-matrix-abc123"
FILES = ["a.mkv", "b.mkv", "c.mkv"]


def info(name):
    return {"file": name, "duration": "0:10:00", "width": 1920, "height": 1080,
            "audio_tracks": 1, "subtitle_tracks": 0}


@pytest.fixture
def answer(monkeypatch):
    """Give the answers in order. The input ends after the last one."""
    def script(*answers):
        left = list(answers)

        def reply(question):
            if not left:
                raise EOFError
            return left.pop(0)
        monkeypatch.setattr("builtins.input", reply)
    return script


def names(plan):
    return [(i["action"], i["new_name"]) for i in plan["items"]]


def ask(tmp_path, files=FILES):
    return manual.ask(tmp_path, [info(f) for f in files])


def test_the_answers_make_a_plan_that_applies_with_no_review(answer, tmp_path, script):
    answer("", "The Matrix", "1999", "", "m", "e", "Bullet Time", "", "r", "y")

    plan = ask(tmp_path)

    assert names(plan) == [("feature", "The Matrix (1999).mkv"),
                           ("extra", "Bullet Time-featurette.mkv"), ("reject", "")]
    assert agent.check(plan, set(FILES)) is None
    assert script("disc-apply")._auto_blockers(plan["items"]) == []


def test_an_interrupted_run_continues_from_its_last_answer(answer, tmp_path):
    answer("", "The Matrix", "1999", "", "m", "e", "Bullet Time", "short")
    assert ask(tmp_path) is None

    answer("r", "y")

    assert names(ask(tmp_path))[1] == ("extra", "Bullet Time-short.mkv")


def test_a_second_version_of_the_film_gets_its_own_edition(answer, tmp_path):
    answer("", "Alien", "1979", "", "m", "m", "", "m", "Director's Cut", "y")

    assert names(ask(tmp_path, FILES[:2])) == [
        ("feature", "Alien (1979).mkv"),
        ("feature", "Alien (1979) {edition-Director's Cut}.mkv")]


def test_two_extras_cannot_have_one_name(answer, tmp_path):
    answer("", "Alien", "1979", "", "e", "Trailer", "trailer",
           "e", "Trailer", "trailer", "e", "Trailer 2", "trailer", "y")

    assert [n for _, n in names(ask(tmp_path, FILES[:2]))] == [
        "Trailer-trailer.mkv", "Trailer 2-trailer.mkv"]


def test_a_changed_film_changes_the_name_of_the_feature(answer, tmp_path):
    answer("", "Alien", "1978", "", "m", "t", "", "Alien", "1979", "", "y")

    assert names(ask(tmp_path, FILES[:1])) == [("feature", "Alien (1979).mkv")]


def test_one_title_can_be_changed_at_the_end(answer, tmp_path):
    answer("", "Alien", "1979", "", "m", "r", "2", "e", "Trailer", "trailer", "y")

    assert names(ask(tmp_path, FILES[:2]))[1] == ("extra", "Trailer-trailer.mkv")


def test_a_name_has_no_character_that_a_file_name_cannot_have(answer, tmp_path):
    answer("", "Alien: Romulus", "2024", "", "m", "e", "Before/After: 4:3", "", "y")

    assert [n for _, n in names(ask(tmp_path, FILES[:2]))] == [
        "Alien - Romulus (2024).mkv", "Before-After - 4-3-featurette.mkv"]


def test_the_episodes_of_a_show_get_their_season_and_number(answer, tmp_path, script):
    answer("t", "Batman: Beyond", "2", "4", "5-6", "s0e1", "y")

    plan = ask(tmp_path)

    assert names(plan) == [("episode", "Batman - Beyond - s02e04.mkv"),
                           ("episode", "Batman - Beyond - s02e05-e06.mkv"),
                           ("episode", "Batman - Beyond - s00e01.mkv")]
    assert agent.check(plan, set(FILES)) is None
    assert script("disc-apply")._auto_blockers(plan["items"]) == []


def test_a_show_keeps_the_name_of_its_folder(answer, tmp_path, tv_library):
    (tv_library / "Batman - Beyond").mkdir()
    answer("t", "batman: beyond", "2", "4", "y")

    assert names(ask(tmp_path, FILES[:1])) == [("episode", "Batman - Beyond - s02e04.mkv")]


def test_a_change_from_movie_to_show_asks_for_the_titles_again(answer, tmp_path):
    answer("", "Firefly", "2002", "", "m", "e", "Gag Reel", "other",
           "t", "t", "Firefly", "1", "3", "y")

    assert names(ask(tmp_path, FILES[:2])) == [
        ("episode", "Firefly - s01e03.mkv"), ("extra", "Gag Reel-other.mkv")]


@pytest.fixture
def identify(script, root, monkeypatch):
    stage = script("disc-identify")
    manifest.save(manifest.new(SLUG, "fp", "THE_MATRIX", "bluray"))
    manifest.advance_slug(SLUG, manifest.RIPPED)
    (root / SLUG / "raw").mkdir()
    (root / SLUG / "raw" / "a.mkv").write_bytes(b"")
    monkeypatch.setattr(stage.shutil, "which", lambda tool: tool)
    monkeypatch.setattr(stage.claude, "available", lambda: False)
    monkeypatch.setattr(stage.evidence, "gather", lambda *args, **kwargs: [info("a.mkv")])
    monkeypatch.setattr(stage.notify, "alert", lambda title, message: None)

    def run(*argv):
        monkeypatch.setattr("sys.argv", ["disc-identify", SLUG, *argv])
        return stage.main()
    return run


def status_row(script):
    row, = script("disc-status")._rows()
    return row["group"], row["command"]


def test_manual_naming_moves_the_disc_forward(identify, answer, root):
    answer("", "Alien", "1979", "", "m", "y")

    assert identify("--manual") == 0

    assert manifest.load(SLUG)["state"] == manifest.IDENTIFIED
    assert not (root / SLUG / "manual.json").exists()


def test_names_from_a_person_are_not_shown_as_unreviewed(identify, answer, script,
                                                         root, monkeypatch):
    answer("", "Alien", "1979", "", "m", "y")
    identify("--manual")
    monkeypatch.setattr("sys.argv", ["disc-apply", SLUG, "--auto"])

    script("disc-apply").main()

    assert (root / SLUG / "raw" / "Alien (1979).mkv").exists()
    row, = script("disc-status")._rows()
    assert "Named automatically, not reviewed" not in row["details"]


def test_a_disc_with_incomplete_names_waits_for_the_person(identify, answer, script):
    """The session must not start the agent for a disc that a person is naming."""
    answer("", "Alien", "1979", "")

    identify("--manual")

    assert script("disc-run")._next_action(manifest.load(SLUG)) == (None, None)
    assert status_row(script) == ("needs you", f"disc-identify {SLUG} --manual")


def test_with_no_claude_code_the_disc_waits_for_names(identify, script):
    assert identify() == 1

    assert status_row(script) == ("needs you", f"disc-identify {SLUG} --manual")


def test_a_disc_that_the_agent_is_working_on_is_refused(identify, answer):
    answer("", "Alien", "1979", "", "m", "y")
    with locks.hold(locks.AGENT):
        locks.report(locks.AGENT, SLUG, "Identifying the titles")

        with pytest.raises(SystemExit):
            identify("--manual")

    assert manifest.load(SLUG)["state"] == manifest.RIPPED


def test_names_that_are_applied_are_not_asked_for_again(identify, answer, root):
    planlib.save({"items": [{"file": "a.mkv", "applied": "Alien (1979).mkv"}]}, root / SLUG)

    with pytest.raises(SystemExit):
        identify("--manual")
