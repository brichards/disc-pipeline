"""An agent with no schema support can return a plan that disc-apply cannot use."""

import pytest

from discpipe import agent

ITEM = {"file": "a.mkv", "action": "feature", "new_name": "Film (1999).mkv",
        "extra_type": "", "confidence": "high", "evidence": "title card"}


def plan(**changes):
    return {"title": "Film", "items": [{**ITEM, **changes}]}


def test_a_good_plan_passes():
    assert agent.check(plan(), {"a.mkv"}) is None


@pytest.mark.parametrize("bad, reason", [
    ({"items": [ITEM]}, "no title"),
    ({"title": "Film", "items": []}, "no items"),
    ({"title": "Film", "items": ["a.mkv"]}, "not an object"),
    ({"title": "Film", "items": [{"file": "a.mkv"}]}, "no action for a.mkv"),
    (plan(action="keep"), "wrong action"),
    (plan(confidence="certain"), "wrong confidence"),
    (plan(extra_type="blooper"), "wrong extra_type"),
    (plan(new_name=None), "wrong new_name"),
    (plan(file="b.mkv"), "not in the rip: b.mkv"),
])
def test_a_plan_that_cannot_be_used_is_a_failure(bad, reason):
    failure = agent.check(bad, {"a.mkv"})

    assert reason in failure.message
    assert failure.retryable is False


def tv(*names, media_type="tv"):
    return {"title": "Firefly", "media_type": media_type, "items": [
        {**ITEM, "action": "episode", "new_name": name} for name in names]}


def test_a_good_tv_plan_passes():
    assert agent.check(tv("Firefly - s01e01.mkv", "Firefly - s01e02-e03.mkv")) is None


@pytest.mark.parametrize("bad, reason", [
    (tv("Firefly - 1x01.mkv"), "wrong episode name"),
    (tv("Firefly - s01e01 - Serenity.mkv"), "wrong episode name"),
    (tv("Firefly - s01e01.mkv", "Firefly (2002) - s01e02.mkv"), "more than one show"),
    (tv("Firefly - s01e01.mkv", media_type="movie"), "episode on a movie disc"),
    ({**plan(), "media_type": "tv"}, "feature on a tv disc"),
    ({**plan(), "media_type": "television"}, "wrong media_type"),
])
def test_a_tv_plan_that_puts_an_episode_in_the_wrong_place_is_a_failure(bad, reason):
    assert reason in agent.check(bad).message
