import os

import numpy as np
import pytest
import yaml

from heavenremix.plan import draft
from heavenremix.story import StoryError, load, points


def write(folder, work, scenes, songs=("dusk", "dawn")):
    path = os.path.join(folder, "try.yaml")
    with open(path, "w") as f:
        yaml.safe_dump(dict(work=work, songs=list(songs), scenes=scenes), f)
    return path


def test_zero_is_not_off():
    assert points([[0, 0], [4, "off"], [8, False]], 16) == [[0.0, 0.0], [4.0, -120.0], [8.0, -120.0]]
    assert points(0, 16) == [[0.0, 0.0]]
    assert points("off", 16) == [[0.0, -120.0]]


def test_scenes_follow_each_other(studio):
    folder, work, _ = studio
    cross = {"cross": True, "bars": 8, "tempo": [120, 132], "chords": ["Am F C G Dm Bb F C"]}
    story = load(write(folder, work, [{"play": "dusk", "bars": ["start", 16]}, cross, {"play": "dawn", "bars": [4, "end"]}]))
    first, middle, last = story.scenes
    assert abs(first.length - 32) < 0.05
    assert abs(middle.start - first.length) < 1e-6
    steps = np.diff(middle.beats)
    assert abs(60 / steps[0] - 120) < 0.5 and abs(60 / steps[-1] - 132) < 0.5
    assert middle.chords[:5] == ["Am"] * 4 + ["F"]
    assert abs(last.start - middle.start - middle.length) < 1e-6


@pytest.mark.parametrize(
    "scene, words",
    [
        ({"play": "noon"}, "not in songs"),
        ({"play": "dusk", "volume": 3}, "does not know volume"),
        ({"play": "dusk", "layers": [{"pads": {}}]}, "no such layer"),
        ({"play": "dusk", "layers": [{"pad": {"level": "loud"}}]}, "should be a number"),
        ({"play": "dusk", "layers": [{"tune": {"notes": "H5:2"}}]}, "not a note"),
        ({"play": "dusk", "bars": [0, 8], "layers": [{"tune": {"notes": "A5:4", "times": 9}}]}, "the tune lasts"),
        ({"play": "dusk", "layers": [{"loop": {"song": "dawn", "bars": [18, 8]}}]}, "are outside dawn"),
        ({"play": "dusk", "layers": [{"loop": {"song": "dawn", "bars": [[4, 8], [18, 8]]}}]}, "are outside dawn"),
        ({"play": "dusk", "layers": [{"loop": {"song": "dawn", "follow": True, "pace": 2}}]}, "pace is how many"),
        ({"play": "dusk", "layers": [{"phrase": {"song": "dawn"}}]}, "needs from"),
        ({"play": "dusk", "bars": [0, 8], "layers": [{"phrase": {"song": "dawn", "from": [4, 1], "lands": [2, 9]}}]}, "inside the scene"),
        ({"cross": True, "bars": 8, "tempo": 120, "chords": ["Am F"]}, "only 2 bars of chords"),
        ({"cross": True, "bars": 1, "tempo": 120, "chords": ["Am/F/C"]}, "should be one chord"),
    ],
)
def test_mistakes_are_explained(studio, scene, words):
    folder, work, _ = studio
    with pytest.raises((StoryError, ValueError), match=words):
        load(write(folder, work, [scene]))


def test_unknown_song_says_what_to_run(studio):
    folder, work, _ = studio
    with pytest.raises(StoryError, match="heaven listen"):
        load(write(folder, work, [{"play": "noon"}], songs=["noon"]))


def test_fix_chords(studio):
    folder, work, _ = studio
    path = os.path.join(folder, "fix.yaml")
    with open(path, "w") as f:
        yaml.safe_dump(dict(work=work, songs={"dusk": {"fix_chords": {2: "Em D/G"}}}, scenes=[{"play": "dusk"}]), f)
    assert load(path).songs["dusk"].chords[8:16] == ["Em"] * 4 + ["D"] * 2 + ["G"] * 2


@pytest.mark.parametrize("full, weave", [(False, None), (True, None), (True, "dawn")])
def test_drafts_are_valid_stories(studio, full, weave):
    folder, work, charts = studio
    path = os.path.join(folder, "draft.yaml")
    with open(path, "w") as f:
        f.write(f"work: {work}\n" + draft(charts["dusk"], charts["dawn"], charts[weave] if weave else None, full, bars=16))
    story = load(path)
    assert [s.kind for s in story.scenes] == ["play", "cross", "play"]
    if full:
        assert abs(story.scenes[0].length - charts["dusk"]["end"]) < 0.05  # every bar, but not the silence after them


def test_the_example_is_a_valid_story(studio):
    _, work, _ = studio
    story = load(os.path.join(os.path.dirname(__file__), "..", "examples", "dusk-to-dawn.yaml"), work)
    assert [s.bars for s in story.scenes][:2] == [20, 32]


def test_no_long_dashes_anywhere():
    root = os.path.join(os.path.dirname(__file__), "..")
    for folder, _, files in os.walk(root):
        if any(part.startswith(".git") or part in ("build", "heaven_remix.egg-info") for part in folder.split(os.sep)):
            continue
        for name in files:
            if name.endswith((".md", ".py", ".yaml", ".yml", ".toml", ".json", ".svg")):
                with open(os.path.join(folder, name), encoding="utf-8") as f:
                    assert chr(0x2014) not in f.read(), f"{name} has a long dash"
