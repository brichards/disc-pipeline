"""A new disc of a show goes into the folder that the show already has."""

import pytest

from discpipe import config, library


@pytest.mark.parametrize("folders, show, expected", [
    (["Daniel Tigers Neighborhood"], "Daniel Tiger's Neighborhood", "Daniel Tigers Neighborhood"),
    (["VeggieTales (1993)"], "Veggietales", "VeggieTales (1993)"),
    (["Turtles (2003)", "Turtles (2012)"], "Turtles", "Turtles"),
    (["Turtles (2003)", "Turtles (2012)"], "Turtles (2012)", "Turtles (2012)"),
    (["Turtles (2003)"], "Turtles (2012)", "Turtles (2012)"),
    (["Batman Beyond"], "Batman", "Batman"),
])
def test_a_show_matches_only_its_own_folder(tv_library, folders, show, expected):
    for name in folders:
        (tv_library / name).mkdir()

    assert library.folder_for(show) == expected


def test_a_library_that_is_not_mounted_has_no_shows(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "NAS_TV", tmp_path / "absent")

    assert library.shows() == []
