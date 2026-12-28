"""One whole remix, from two tiny songs to two finished masters."""

import os

import numpy as np
from pedalboard import LowpassFilter

from heavenremix.audio import SR, fx, level, read
from heavenremix.check import Report, check, energy
from heavenremix.master import master_all
from heavenremix.plan import draft
from heavenremix.render import BUSES, matching_bars, render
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
