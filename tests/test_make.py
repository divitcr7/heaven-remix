"""One whole remix, from two tiny songs to two finished masters."""

import os

import numpy as np
import pytest
import yaml
from pedalboard import LowpassFilter

from heavenremix.audio import SR, fx, level, read
from heavenremix.check import Report, check, energy, natural
from heavenremix.master import master_all
from heavenremix.plan import draft
from heavenremix.render import BUSES, LEAD_IN, SEAM, Canvas, loop, matching_bars, phrase, render
from heavenremix.story import load


def test_followers_stay_close_in_key(studio):
    folder, work, charts = studio
    path = os.path.join(folder, "make.yaml")
    with open(path, "w") as f:
        f.write(f"work: {work}\n" + draft(charts["dusk"], charts["dawn"], full=True, bars=16, title="Dusk to Dawn"))
    song = load(path).songs["dawn"]
    found = matching_bars(song, [("Dm", 4), ("Bb", 4), ("Em", 4)])
    assert [shift for _, shift in found] == [0, 0, 2]
    assert found[1][0] == found[0][0] + 1


def _scene(studio, layers, bars=8, tempo=120):
    folder, work, _ = studio
    path = os.path.join(folder, "scene.yaml")
    with open(path, "w") as f:
        yaml.safe_dump(dict(work=work, songs=["dusk", "dawn"], scenes=[dict(cross=True, bars=bars, tempo=tempo, chords=["Am"] * bars, layers=layers)]), f)
    story = load(path)
    return story, story.scenes[0]


def test_pace_lets_three_beats_pass_in_two(studio):
    story, scene = _scene(studio, [{"loop": {"song": "dusk", "stems": ["drums"], "bars": [[4, 12]], "pace": 1.5}}], tempo=80)
    canvas = Canvas(scene)
    loop(canvas, story.songs, scene.layers[0])
    out = canvas.bus["low"] + canvas.bus["drums"]
    song = story.songs["dusk"]                                   # 80 bpm here at pace 1.5 is the song's own 120
    a, b = song.time(4), song.time(8)
    original = read(os.path.join(song.folder, "drums.wav"), a, b)
    i = int(LEAD_IN * SR)
    x, y = original.mean(1), out[i : i + len(original)].mean(1)
    assert np.corrcoef(x, y)[0, 1] > 0.9
    assert scene.length == pytest.approx(24, abs=0.01) and SEAM < 0.1


def test_a_phrase_lands_on_its_bar(studio):
    story, scene = _scene(studio, [{"phrase": {"song": "dusk", "stems": ["drums"], "from": [5.5, 1], "lead": 0.5, "lands": [2, 6]}}])
    canvas = Canvas(scene)
    phrase(canvas, story.songs, scene.layers[0])
    song = story.songs["dusk"]
    original = read(os.path.join(song.folder, "drums.wav"), song.time(6), song.time(6.25)).mean(1)
    for bar in (2, 6):
        i = int(round((LEAD_IN + scene.at(bar)) * SR))
        assert np.corrcoef(original, canvas.bus["music"][i : i + len(original)].mean(1))[0, 1] > 0.95


def test_natural_hears_a_gap_and_a_stuck_loop(studio):
    short = {"loop": {"song": "dusk", "stems": ["drums", "bass", "other"], "bars": [8, 4]}}
    story, _ = _scene(studio, [short], bars=20)
    render(story, say=lambda _: None)
    load_bus = lambda name: read(os.path.join(story.work, "_mix", f"{name}.wav"))
    buses = {name: load_bus(name) for name in BUSES}
    report = Report(say=lambda _: None)
    natural(story, buses.get, report)
    assert [text for text in report.failed if "comes round too often" in text]
    assert not [text for text in report.failed if "drops out" in text]
    for x in buses.values():
        x[int(20 * SR) : int(20.7 * SR)] = 0
    report = Report(say=lambda _: None)
    natural(story, buses.get, report)
    assert [text for text in report.failed if "drops out" in text]


def test_a_ghost_leaves_only_its_room(studio):
    story, scene = _scene(studio, [{"phrase": {"song": "dusk", "stems": ["other"], "from": [6, 1], "lands": [2], "ghost": True, "echo": 1}}])
    canvas = Canvas(scene)
    phrase(canvas, story.songs, scene.layers[0])
    assert level(canvas.bus["music"]) < -150
    assert level(canvas.bus["wide"]) > -80


def test_a_phrase_keeps_its_speed_in_a_foreign_tempo(studio):
    story, scene = _scene(studio, [{"phrase": {"song": "dusk", "stems": ["drums"], "from": [5.5, 1], "lead": 0.5, "lands": [2]}}], tempo=68)
    canvas = Canvas(scene)
    phrase(canvas, story.songs, scene.layers[0])
    song = story.songs["dusk"]                                   # 120 against 68 is no simple relation, so nothing is stretched
    original = read(os.path.join(song.folder, "drums.wav"), song.time(6), song.time(6.25)).mean(1)
    i = int(round((LEAD_IN + scene.at(2)) * SR))
    assert np.corrcoef(original, canvas.bus["music"][i : i + len(original)].mean(1))[0, 1] > 0.95


def test_a_bridge_and_a_muted_line_are_checked(studio):
    folder, work, _ = studio
    path = os.path.join(folder, "bridge.yaml")
    scenes = [
        {"play": "dusk", "bars": ["start", 12], "voice": [[0, 0], [8, 0], [8.2, "off"]]},
        {"play": "dawn", "name": "bridge", "bars": [4, 12], "voice": "off", "crossing": True},
        {"play": "dawn", "bars": [12, "end"]},
    ]
    with open(path, "w") as f:
        yaml.safe_dump(dict(work=work, songs=["dusk", "dawn"], scenes=scenes), f)
    story = load(path)
    render(story, say=lambda _: None)
    buses = {name: read(os.path.join(story.work, "_mix", f"{name}.wav")) for name in BUSES}
    report = Report(say=lambda _: None)
    natural(story, buses.get, report)
    texts = [text for _, text in report.rows]
    assert any("around bridge" in text for text in texts)
    assert any("taken out of dusk" in text for text in texts) and not [text for text in report.failed if "taken out" in text]
    for x in buses.values():                                     # and now the song drops out where its singer used to be
        x[int(19 * SR) : int(19.8 * SR)] = 0
    report = Report(say=lambda _: None)
    natural(story, buses.get, report)
    assert [text for text in report.failed if "taken out of dusk" in text]


def test_a_whole_remix(studio):
    folder, work, charts = studio
    path = os.path.join(folder, "make.yaml")
    with open(path, "w") as f:
        f.write(f"work: {work}\n" + draft(charts["dusk"], charts["dawn"], full=True, bars=16, title="Dusk to Dawn"))
    story = load(path)
    render(story, say=lambda _: None)
    out = os.path.join(folder, "out")
    files = master_all(story, ["loud", "360"], out, say=lambda _: None)
    lines = []
    report = check(story, say=lines.append)
    assert not report.failed, "\n".join(report.failed)
    assert all(os.path.getsize(f) > 1e6 for f in files)

    # and the energy check has to notice when the way into the crossing goes dull
    mix = sum(read(os.path.join(work, "_mix", f"{bus}.wav")) for bus in BUSES)
    start = story.scenes[1].start
    a, b = int((start - 14) * SR), int(start * SR)
    mix[a:b] = fx(mix[a:b], *[LowpassFilter(300) for _ in range(3)])
    report = Report(say=lambda _: None)
    energy(story, mix, report)
    assert any("highs" in text for text in report.failed)
    assert np.isfinite(level(mix))
