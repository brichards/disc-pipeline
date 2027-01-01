"""A decode check reports on the decoders, not on the muxer it writes into."""

import subprocess

import pytest

from discpipe import verify

MUXER = ("[null @ 0x7fcee88156c0] Application provided invalid, non "
         "monotonically increasing dts to muxer in stream 0: 4 >= 4")
DECODER = "[mpeg2video @ 0x7f8851309e80] ac-tex damaged at 12 7"


def stub_ffmpeg(monkeypatch, stderr, returncode=0):
    def fake_run(argv, **kwargs):
        return subprocess.CompletedProcess(argv, returncode, stdout="",
                                           stderr=stderr)
    monkeypatch.setattr(verify.subprocess, "run", fake_run)


def test_muxer_timestamp_complaints_are_not_decode_errors(monkeypatch, tmp_path):
    """DVD MPEG-2 emits thousands of these on a perfectly good rip."""
    stub_ffmpeg(monkeypatch, "\n".join([MUXER] * 11754))

    check = verify.decode(tmp_path / "movie.mkv")

    assert check.clean
    assert check.errors == []


def test_decoder_errors_still_fail(monkeypatch, tmp_path):
    stub_ffmpeg(monkeypatch, "\n".join([MUXER, DECODER, MUXER]))

    check = verify.decode(tmp_path / "movie.mkv")

    assert not check.clean
    assert check.errors == [DECODER]


def test_a_nonzero_exit_fails_even_with_no_error_lines(monkeypatch, tmp_path):
    stub_ffmpeg(monkeypatch, "", returncode=1)

    check = verify.decode(tmp_path / "movie.mkv")

    assert not check.clean
    assert not check.finished


@pytest.mark.parametrize("line", [MUXER, "", "   "])
def test_nothing_reportable_reads_as_clean(monkeypatch, tmp_path, line):
    stub_ffmpeg(monkeypatch, line)

    assert verify.decode(tmp_path / "movie.mkv").clean


def test_the_damage_is_given_by_its_times(monkeypatch, tmp_path):
    stub_ffmpeg(monkeypatch, "\n".join([
        "out_time_us=N/A", "out_time_us=6046801458", "progress=continue", DECODER,
        "out_time_us=6049100000", "progress=continue", DECODER,
        "out_time_us=6113826750", "progress=continue", DECODER, "progress=end"]))

    check = verify.decode(tmp_path / "movie.mkv")

    assert check.errors == [DECODER] * 3
    title = {"index": 0, "verify": {"places": verify.places(check.times)}}
    assert verify.describe(title) == "title 0, around 1:40:46 and 1:41:53"


def test_many_damaged_places_are_counted():
    title = {"index": 4, "verify": {"places": [60, 120, 180, 240, 300]}}

    assert verify.describe(title) == "title 4, around 0:01:00, 0:02:00, 0:03:00, and 2 more"
