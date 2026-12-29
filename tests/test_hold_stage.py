"""A hold with no stage kept the stage of an earlier hold of the same disc."""

from discpipe import manifest


def test_a_ship_hold_replaces_the_stage_of_an_earlier_hold(script, root):
    slug = "the-matrix-abc123"
    manifest.save(manifest.new(slug, "fp", "THE_MATRIX", "bluray"))
    manifest.hold(manifest.load(slug), "needs review", stage="apply")

    script("disc-ship")._hold(slug, "rsync exited 23")

    assert manifest.load(slug)["held_stage"] == "ship"
