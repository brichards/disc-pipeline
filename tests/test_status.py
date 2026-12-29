"""disc-status shows the active step of a disc, and the correct next command.

Its count of files is what disc-transcode will actually transcode.

It counted every feature and extra, named or not, while disc-transcode skips
an item review left without a name. A disc in that state showed a transcode
count that could never complete.
"""

import json
import os
import time

import pytest

from discpipe import locks, manifest, plan as planlib


def write_plan(root, items):
    rip = root / "a-disc"
    rip.mkdir()
    (rip / "plan.json").write_text(json.dumps({"items": items}))
    return rip


def test_an_unnamed_feature_is_not_waiting_to_be_transcoded(script, root):
    status = script("disc-status")
    rip = write_plan(root, [
        {"file": "a.mkv", "action": "feature", "new_name": "Film (1997).mkv",
         "transcode": {"status": "done"}},
        {"file": "b.mkv", "action": "feature", "new_name": ""},
    ])

    assert status._progress(rip, {}, manifest.APPLIED) == "1/1 transcoded"


def test_a_declined_item_is_not_counted(script, root):
    status = script("disc-status")
    rip = write_plan(root, [
        {"file": "a.mkv", "action": "feature", "new_name": "Film (1997).mkv"},
        {"file": "b.mkv", "action": "extra", "new_name": "Trailer-trailer.mkv",
         "decision": planlib.DECLINE},
    ])

    assert status._progress(rip, {}, manifest.APPLIED) == "0/1 transcoded"


def test_a_review_hold_points_at_disc_apply(script, root):
    status = script("disc-status")
    slug = "men-in-black-ii-b23680"
    manifest.save(manifest.new(slug, "fp", "MEN_IN_BLACK_II", "bluray"))
    (root / slug / "plan.json").write_text(json.dumps({"items": []}))
    manifest.hold(manifest.load(slug), "needs review: 1 item(s)", stage="apply")

    row = status._queue_row(root / slug, {}, session=False)

    assert row["group"] == status.NEEDS_YOU
    assert row["command"] == f"disc-apply {slug}"


SLUG = "the-two-towers-95421b"


def held(reason="needs 102.4 GB", **hold):
    manifest.save(manifest.new(SLUG, "fp", "THE_TWO_TOWERS", "bluray"))
    manifest.hold(manifest.load(SLUG), reason, **hold)


def test_a_rip_in_progress_is_not_shown_as_held(script, root):
    """The hold of an earlier try stays in the manifest until the rip ends."""
    status = script("disc-status")
    held(retryable=True, stage="rip")

    with locks.hold(locks.DRIVE):
        locks.report(locks.DRIVE, SLUG, "Ripping title 1 of 1", 5)
        row, = status._rows()

    assert row["group"] == status.RUNNING
    assert row["details"] == ["Ripping title 1 of 1, 5%, 0 min so far"]
    assert row["command"] == ""


def test_a_step_whose_process_ended_is_not_shown_as_active(script, root):
    status = script("disc-status")
    held(retryable=True, stage="rip")
    pid = os.fork()
    if pid == 0:
        with locks.hold(locks.DRIVE):
            locks.report(locks.DRIVE, SLUG, "Ripping title 1 of 1", 5)
            os._exit(1)
    os.waitpid(pid, 0)
    assert SLUG in (locks.LOCK_DIR / "drive.lock").read_text()

    row, = status._rows()

    assert row["group"] == status.WAITING


def test_a_refused_lock_keeps_the_record_of_its_holder(root):
    with locks.hold(locks.CPU):
        locks.report(locks.CPU, SLUG, "Transcoding file 1 of 1", 55)
        assert not locks.is_free(locks.CPU)

        assert locks.active_steps()[SLUG]["percent"] == 55


@pytest.mark.parametrize("stage", ["rip", "identify", "ship"])
def test_a_retry_command_is_for_the_stage_that_held_the_disc(script, root, stage):
    status = script("disc-status")
    held(retryable=True, stage=stage)

    row, = status._rows()

    assert row["command"] == f"disc-{stage} {SLUG}"
    assert row["group"] == status.WAITING


def test_a_rip_with_read_errors_is_checked_before_it_is_identified(script, root):
    status = script("disc-status")
    data = manifest.new(SLUG, "fp", "THE_TWO_TOWERS", "bluray")
    data["rip"]["suspect"] = True
    manifest.advance(data, manifest.RIPPED)

    row, = status._rows()

    assert row["command"] == f"disc-verify {SLUG}"


@pytest.mark.parametrize("minutes, shown", [(12, "12 min so far"), (203, "3 h 23 min so far")])
def test_the_time_of_a_step(script, minutes, shown):
    record = {"step": "Identifying the titles", "since": time.time() - minutes * 60}

    assert script("disc-status")._step(record) == f"Identifying the titles, {shown}"


def test_the_number_of_a_command_runs_that_command(script, root, monkeypatch, capsys):
    status = script("disc-status")
    held(retryable=True, stage="ship")
    ran = []
    monkeypatch.setattr("sys.argv", ["disc-status"])
    monkeypatch.setattr(status.disc, "available_bytes", lambda path: 0)
    monkeypatch.setattr(status.menu, "usable", lambda: True)
    monkeypatch.setattr(status.menu, "choose", lambda question, count: 1)
    monkeypatch.setattr(status.os, "execv", lambda path, argv: ran.append((path, argv)))

    status.main()

    assert f"[1] disc-ship {SLUG}" in capsys.readouterr().out
    assert ran == [(status.BIN / "disc-ship", ["disc-ship", SLUG])]


def test_a_pipe_gets_no_numbers_and_no_prompt(script, root, monkeypatch, capsys):
    status = script("disc-status")
    held(retryable=True, stage="ship")
    monkeypatch.setattr("sys.argv", ["disc-status"])
    monkeypatch.setattr(status.disc, "available_bytes", lambda path: 0)

    assert status.main() == 0

    out = capsys.readouterr().out
    assert f"    disc-ship {SLUG}" in out
    assert "Run a command" not in out
