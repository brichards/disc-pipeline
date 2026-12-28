"""A Blu-ray can list one title more than once. disc-rip rips one copy."""

import pytest

from discpipe import triage


def record(index, source_file, segment_map, seconds, chapters, audio, subtitles):
    return {"index": index, "source_file": source_file, "segment_map": segment_map,
            "seconds": seconds, "chapters": chapters, "audio_tracks": audio,
            "subtitle_tracks": subtitles}


RELOADED = [
    record(0, "00055.mpls", "4", 340, 34, 0, 0),
    record(1, "00800.mpls", "2", 8297, 36, 17, 56),
    record(2, "00801.mpls", "2", 8297, 36, 7, 10),
    record(3, "00002.m2ts", "2", 8297, 0, 19, 64),
    record(4, "00004.m2ts", "4", 340, 0, 0, 0),
]


@pytest.mark.parametrize("titles", [RELOADED, RELOADED[::-1]])
def test_the_copy_with_chapters_and_the_most_tracks_is_kept(titles):
    assert triage.copies(titles) == {2: 1, 3: 1, 4: 0}


def test_a_copy_with_no_audio_does_not_replace_a_copy_with_audio():
    titles = [record(0, "00800.mpls", "2", 8297, 36, 0, 0),
              record(1, "00002.m2ts", "2", 8297, 0, 19, 64)]

    assert triage.skips(titles, "all") == {0: "no audio"}


@pytest.mark.parametrize("other", [
    record(1, "00801.mpls", "2", 7900, 36, 17, 56),
    record(1, "00801.mpls", "2,3", 8297, 36, 17, 56),
])
def test_a_title_with_a_different_runtime_or_segments_is_not_a_copy(other):
    assert triage.copies([record(0, "00800.mpls", "2", 8297, 36, 17, 56), other]) == {}


def test_dvd_titles_are_not_compared():
    titles = [record(i, "", "1,2,3", 1320, 5, 1, 1) for i in range(2)]

    assert triage.copies(titles) == {}
