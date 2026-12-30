import numpy as np
import pytest

from heavenremix.demo import SONGS
from heavenremix.listen import _track_pulse, find_tempos, hum, level_ride, phrases
from heavenremix.audio import SR


@pytest.mark.parametrize("name", list(SONGS))
def test_finds_tempo_bars_and_chords(studio, name):
    _, _, charts = studio
    chart, recipe = charts[name], SONGS[name]
    assert abs(chart["bpm"] - recipe["bpm"]) < 0.1
    expected = np.arange(len(chart["bars"])) * 240 / recipe["bpm"]
    assert np.abs(np.array(chart["bars"])[:, 0] - expected).max() < 0.008
    wanted = [c for b in range(len(chart["bars"])) for c in [recipe["chords"][b % 4]] * 4]
    assert np.mean([a == b for a, b in zip(chart["chords"], wanted)]) > 0.95


def test_loops_have_drums_and_little_voice(studio):
    _, _, charts = studio
    first, count = charts["dusk"]["loops"]["beat"][0]
    assert min(charts["dusk"]["levels"]["drums"][first : first + count]) > -30


def test_a_beat_switch_gives_two_tempos():
    frames = 22050 / 64
    onsets = np.zeros(int(100 * frames))
    for start, stop, bpm in ((0, 50, 100), (50, 100, 140)):
        for t in np.arange(start, stop, 30 / bpm):
            onsets[int(t * frames)] = 1
    parts = find_tempos(onsets, 100.0)
    assert [round(p[2]) for p in parts] == [100, 140]
    assert abs(parts[0][1] - 50) < 6


def test_a_slow_song_can_be_named():
    frames = 22050 / 64
    onsets = np.zeros(int(80 * frames))
    for t in np.arange(0, 80, 30 / 62):
        onsets[int(t * frames)] = 1
    assert abs(find_tempos(onsets, 80.0, bpm=62)[0][2] - 62) < 0.2


def test_a_beatless_opening_keeps_the_beat_of_the_rest():
    frames = 22050 / 64
    rng = np.random.default_rng(3)
    onsets = np.zeros(int(120 * frames))
    onsets[: int(25 * frames)] = rng.random(int(25 * frames)) * 0.3  # singing, no drums
    for t in np.arange(25, 120, 0.25):
        onsets[int(t * frames)] = 1
    pulse = _track_pulse(onsets, 0, 120, 120)
    off = (pulse + 0.125) % 0.25 - 0.125
    assert np.abs(off[(pulse > 0) & (pulse < 120)]).max() < 0.01


def test_ride_lifts_quiet_parts():
    t = np.arange(40 * SR) / SR
    x = np.sin(2 * np.pi * 440 * t) * np.where(t < 20, 0.02, 0.3)
    ride = level_ride(np.stack([x, x], 1).astype("float32"))
    assert ride[80] > ride[320] + 5
    assert ride.max() <= 9.5


def test_phrases_join_short_gaps():
    x = np.zeros((10 * SR, 2), "float32")
    for a, b in ((1, 2), (2.2, 3), (6, 7)):
        x[int(a * SR) : int(b * SR)] = 0.2
    found = phrases(x)
    assert len(found) == 2
    assert abs(found[0][1] - 3) < 0.1


def test_hum_names_notes_of_the_chord(studio):
    _, work, charts = studio
    rows = hum(f"{work}/dusk", charts["dusk"], 16, 1)
    assert len(rows) == 8
    strongest = {notes[0][0].rstrip("0123456789") for _, notes in rows[2:]}  # the first beat still holds the chord before it
    assert strongest <= {"A", "C", "E"}
