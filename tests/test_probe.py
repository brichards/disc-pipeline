"""Frame extraction reports success by whether the file appeared.

ffmpeg exits zero on inputs it could not usefully read, so the exit code is
not the signal -- an empty contact sheet would otherwise reach the agent.
"""

import subprocess

from discpipe import probe


def stub_ffmpeg(monkeypatch, creates=None):
    seen = {}

    def fake_run(argv, **kwargs):
        seen["argv"] = argv
        if creates is not None:
            creates.write_bytes(b"png")
        return subprocess.CompletedProcess(argv, 0, stdout=b"", stderr=b"")

    monkeypatch.setattr(probe.subprocess, "run", fake_run)
    return seen


def test_a_missing_output_reads_as_failure_despite_a_clean_exit(monkeypatch, tmp_path):
    out = tmp_path / "frame.png"
    stub_ffmpeg(monkeypatch)

    assert probe._ffmpeg(["-i", "movie.mkv"], out) is False


def test_a_written_output_reads_as_success(monkeypatch, tmp_path):
    out = tmp_path / "frame.png"
    stub_ffmpeg(monkeypatch, creates=out)

    assert probe._ffmpeg(["-i", "movie.mkv"], out) is True


def test_the_command_is_quiet_and_ends_at_the_output(monkeypatch, tmp_path):
    out = tmp_path / "frame.png"
    seen = stub_ffmpeg(monkeypatch, creates=out)

    probe._ffmpeg(["-i", "movie.mkv", "-frames:v", "1"], out)

    assert seen["argv"][:5] == ["ffmpeg", "-nostdin", "-v", "error", "-y"]
    assert seen["argv"][-1] == str(out)


def test_grab_seeks_before_the_input(monkeypatch, tmp_path):
    """-ss after -i decodes everything it skips; on a 20 GB file that is minutes."""
    out = tmp_path / "frame.png"
    seen = stub_ffmpeg(monkeypatch, creates=out)

    probe._grab("movie.mkv", 42.0, out)

    argv = seen["argv"]
    assert argv.index("-ss") < argv.index("-i")


def test_ffprobe_reports_the_runtime_both_ways(monkeypatch, tmp_path):
    """Seconds for comparing against the scan; H:MM:SS for people and the agent."""
    report = ('{"format": {"duration": "5875.269000"},'
              ' "streams": [{"codec_type": "video", "width": 720, "height": 480}]}')
    monkeypatch.setattr(probe.subprocess, "run",
                        lambda argv, **kw: subprocess.CompletedProcess(argv, 0, stdout=report, stderr=""))

    ripped = tmp_path / "Men In Black-01.mkv"
    ripped.write_bytes(b"mkv")

    info = probe.ffprobe(ripped)

    assert info["seconds"] == 5875.27
    assert info["duration"] == "1:37:55"


def idet(*samples):
    """Give the output of the idet filter for each sample, as ffmpeg prints it."""
    left = list(samples)

    def run(argv, **kwargs):
        text = "".join(
            f"[idet] Multi frame detection: TFF:{t:6} BFF:{b:6} Progressive:{p:6} "
            f"Undetermined:     0\n" for t, b, p in ((0, 0, 0), left.pop(0)))
        return subprocess.CompletedProcess(argv, 0, stdout="", stderr=text)
    return run


def test_combing_in_one_part_of_a_title_is_found(monkeypatch, tmp_path):
    monkeypatch.setattr(probe.subprocess, "run", idet(
        (0, 0, 200), (0, 0, 200), (150, 50, 0), (0, 0, 200), (0, 0, 200)))

    assert probe.combed(tmp_path / "a.mkv", 6000) == 0.2


def test_a_title_that_ffmpeg_cannot_sample_has_no_combing(monkeypatch, tmp_path):
    monkeypatch.setattr(probe.subprocess, "run", idet(*[(0, 0, 0)] * 5))

    assert probe.combed(tmp_path / "a.mkv", 6000) == 0
