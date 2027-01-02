"""TheDiscDb names the titles of a disc, and a person or the agent confirms them."""

import pytest

from discpipe import agent, discdb, manual

HASH = "6AD8AF5F52E067C9739AADF266620378"


def title(source_file, segment_map, size, output):
    return {"source_file": source_file, "segment_map": segment_map, "size_bytes": size,
            "rip": {"output": output}}


def record(*titles, kind="Movie", name="Super 8", year=2011):
    return {"media": {"title": name, "year": year, "type": kind},
            "release": {"title": "4K"},
            "titles": [{"source_file": s, "segment_map": m, "size": n, "item": item}
                       for s, m, n, item in titles]}


def named(name, kind="Extra", **number):
    return {"title": name, "type": kind, **number}


def info(name):
    return {"file": name, "duration": "0:10:00", "width": 1920, "height": 1080,
            "audio_tracks": 1, "subtitle_tracks": 0}


@pytest.fixture
def lookup(database):
    def find(titles, found):
        database[f"/api/dischash/{HASH}"] = found
        return discdb.find_disc({"content_hash": HASH, "titles": titles})
    return find


@pytest.fixture
def answer(monkeypatch):
    def script(*answers):
        left = list(answers)
        monkeypatch.setattr("builtins.input", lambda question: left.pop(0))
    return script


def names(plan):
    return [i["new_name"] for i in plan["items"]]


def test_a_bluray_title_gets_the_name_of_its_playlist(lookup):
    known = lookup(
        [title("00257.mpls", "79,84", 5, "a.mkv"), title("00400.mpls", "155", 6, "b.mkv")],
        record(("00258.mpls", "79,84", 5, named("Wrong")),
               ("00257.mpls", "79,84", 5, named("Scoring Super 8")),
               ("00400.mpls", "155", 6, None)))

    assert {f: n["title"] for f, n in known["names"].items()} == {"a.mkv": "Scoring Super 8"}


def test_a_dvd_title_has_no_source_file_and_is_found_by_its_size(lookup):
    known = lookup([title("", "1", 200, "a.mkv")],
                   record(("09", "1", 100, named("Credits")), ("10", "1", 200, named("Demo"))))

    assert known["names"]["a.mkv"]["title"] == "Demo"


def test_a_name_has_no_character_that_the_library_share_refuses(lookup):
    known = lookup([title("1", "1", 1, "a.mkv")],
                   record(("1", "1", 1, named('Filming "Magic"?'))))

    assert known["names"]["a.mkv"]["title"] == "Filming Magic"


@pytest.mark.parametrize("found", [{}, [], {"titles": None}, {"media": {}, "titles": []}])
def test_an_answer_in_a_new_format_does_not_stop_the_stage(lookup, found):
    assert lookup([title("1", "1", 1, "a.mkv")], found) is None


def test_with_no_network_there_are_no_suggestions():
    assert discdb.find_disc({"content_hash": HASH, "titles": []}) is None
    assert discdb.search("Super 8") == []


def test_enter_accepts_each_name_of_a_known_disc(lookup, answer, tmp_path):
    known = lookup(
        [title(n, n, 1, f"{n}.mkv") for n in "abc"],
        record(("a", "a", 1, named("Super 8", "MainMovie")), ("b", "b", 1, named("The Visitor")),
               ("c", "c", 1, named("Army Store", "DeletedScene"))))
    answer("", "", "", "", "", "y")

    plan = manual.ask(tmp_path, [info(f"{n}.mkv") for n in "abc"], known)

    assert names(plan) == ["Super 8 (2011).mkv", "The Visitor-featurette.mkv",
                           "Army Store-deleted.mkv"]
    assert agent.check(plan) is None


def test_a_suggested_name_can_get_a_different_type(lookup, answer, tmp_path):
    known = lookup([title("a", "a", 1, "a.mkv")], record(("a", "a", 1, named("The Visitor"))))
    answer("", "", "e", "", "interview", "y")

    assert names(manual.ask(tmp_path, [info("a.mkv")], known)) == ["The Visitor-interview.mkv"]


def test_a_title_with_no_name_in_the_database_needs_an_answer(lookup, answer, tmp_path):
    known = lookup([title("a", "a", 1, "a.mkv")], record(("a", "a", 1, None)))
    answer("", "", "", "e", "Train Crash", "", "y")

    assert names(manual.ask(tmp_path, [info("a.mkv")], known)) == ["Train Crash-featurette.mkv"]


def test_a_known_show_gives_its_season_and_episodes(lookup, answer, tmp_path):
    known = lookup(
        [title("a", "a", 1, "a.mkv"), title("b", "b", 1, "b.mkv")],
        record(("a", "a", 1, named("The Joker Is Wild", "Episode", season="1", episode="5")),
               ("b", "b", 1, named("Pilot", "Episode", season="0", episode="1")),
               kind="Series", name="Batman", year=1966))
    answer("", "", "", "y")

    plan = manual.ask(tmp_path, [info("a.mkv"), info("b.mkv")], known)

    assert names(plan) == ["Batman - s01e05.mkv", "Batman - s00e01.mkv"]


def test_a_search_gives_the_title_and_the_year(database, answer, tmp_path):
    database["/graphql"] = {"data": {"mediaItems": {"nodes": [
        {"title": "The Matrix", "year": 1999}, {"title": "The Matrix Reloaded", "year": 2003}]}}}
    answer("", "matrix", "2", "", "m", "y")

    assert names(manual.ask(tmp_path, [info("a.mkv")])) == ["The Matrix Reloaded (2003).mkv"]


def test_a_film_that_the_search_does_not_have_keeps_the_typed_title(database, answer, tmp_path):
    database["/graphql"] = {"data": {"mediaItems": {"nodes": [
        {"title": "Blow Out", "year": 1981}]}}}
    answer("", "Blow", "", "2001", "", "m", "y")

    assert names(manual.ask(tmp_path, [info("a.mkv")])) == ["Blow (2001).mkv"]


def test_the_agent_gets_the_names_as_candidates(lookup):
    known = lookup([title("a", "a", 1, "a.mkv")], record(("a", "a", 1, named("The Visitor"))))

    prompt = agent.build_prompt("super-8", "raw", "inventory", "frames", "scratch", known=known)

    assert "- a.mkv: The Visitor (Extra)" in prompt
    assert "TheDiscDb" not in agent.build_prompt("x", "raw", "inventory", "frames", "scratch")
