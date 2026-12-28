"""Two tiny songs, written here from scratch, so the whole engine can be tried and tested without any music files."""

import os

import numpy as np
from pedalboard import HighpassFilter, LowpassFilter

from . import synths
from .audio import SR, db, fade, fx, level, put, silence, write
from .separate import save_parts
from .synths import NOTES, hertz, parse_chord, saw


def _kick():
    t = np.arange(int(0.32 * SR)) / SR
    y = np.sin(2 * np.pi * (48 * t + 9 * (1 - np.exp(-t * 32)))) * np.exp(-t * 11)
    return np.stack([y, y], 1).astype("float32")


def _noise(seconds, decay, low, seed):
    n = int(seconds * SR)
    x = np.random.default_rng(seed).standard_normal((n, 2)).astype("float32")
    return fx(x, HighpassFilter(low)) * np.exp(-np.arange(n) / SR / decay)[:, None].astype("float32")


def tiny_song(bpm, chords, sections, seed=0, swing_hat=2):
    """A song as separate parts. `sections` is a list of (bars, voice, drums) with voice and drums on or off."""
    beat, bars = 60 / bpm, sum(s[0] for s in sections)
    seconds = bars * 4 * beat + 1.5
    parts = {name: silence(seconds) for name in ("vocals", "drums", "bass", "other")}
    kick, snare, hat = _kick(), _noise(0.22, 0.07, 1200, seed + 1) * 0.35, _noise(0.06, 0.018, 7000, seed + 2) * 0.2
    row = [c for b in range(bars) for c in [chords[b % len(chords)]] * 4]
    times = np.arange(len(row) + 1) * beat
    put(parts["other"], synths.sweep(synths.pad(row, times, seed=seed), 900, 2200, 0.1), 0, 6)
    put(parts["other"], synths.sweep(synths.arp(row, times, 2, 64), 1500, 2500, 0.1), 0, -4)
    rng, b = np.random.default_rng(seed + 3), 0
    for length, voice, drums in sections:
        for bar in range(b, b + length):
            root, minor = parse_chord(chords[bar % len(chords)])
            start = bar * 4 * beat
            f = np.full(int(4 * beat * SR), float(hertz(33 + (root - 9) % 12)))
            y = saw(f) + np.sin(2 * np.pi * np.cumsum(f) / SR)
            put(parts["bass"], fade(fx(np.stack([y, y], 1).astype("float32"), LowpassFilter(220), LowpassFilter(400)), 0.01, 0.05), start, -9)
            if drums:
                for k in range(4):
                    put(parts["drums"], kick if k % 2 == 0 else snare, start + k * beat, -4 if k % 2 == 0 else -3)
                    for h in range(swing_hat):
                        put(parts["drums"], hat, start + (k + h / swing_hat) * beat, 0 if h == 0 else -5)
            if voice and bar % 4 != 3:                           # a wordless "voice": one saw through a mouth shaped filter
                tones = [root, root + (3 if minor else 4), root + 7]
                line = [(60 + (tones[rng.integers(3)] - 60) % 12 + 4 * 0, 1.5), (60 + (tones[rng.integers(3)] - 60) % 12, 1.5), (None, 1)]
                x = synths.lead(line, lambda q: q * beat)
                put(parts["vocals"], fx(x, HighpassFilter(300), LowpassFilter(1800)), start, 2)
        b += length
    loud = db(-14 - level(sum(parts.values())))
    return {k: v * loud for k, v in parts.items()}


SONGS = {
    "dusk": dict(bpm=120, chords=["Am", "F", "C", "G"], sections=[(4, 0, 0), (12, 1, 1), (4, 0, 1), (4, 1, 0)], seed=1),
    "dawn": dict(bpm=132, chords=["Dm", "Bb", "F", "C"], sections=[(4, 0, 1), (12, 1, 1), (4, 0, 1)], seed=7, swing_hat=4),
}


def write_songs(folder, work):
    """Write both songs with their parts already split, so nothing has to be downloaded."""
    paths = {}
    for name, recipe in SONGS.items():
        parts = tiny_song(**recipe)
        paths[name] = os.path.join(folder, f"{name}.wav")
        whole = sum(parts.values())
        write(paths[name], whole)
        save_parts(whole, parts, os.path.join(work, name))
    return paths


def demo(folder="heaven-demo"):
    from .check import check
    from .listen import describe, listen
    from .master import master_all
    from .plan import draft
    from .render import render
    from .story import load

    if os.path.exists(folder) and os.listdir(folder):
        raise SystemExit(f"{folder} is not empty. Give the demo a new folder: heaven demo another-name")
    work = os.path.join(folder, "work")
    charts = {}
    for name, path in write_songs(folder, work).items():
        charts[name] = listen(path, name, work)
        print(describe(charts[name]), "\n")
    story_path = os.path.join(folder, "story.yaml")
    with open(story_path, "w") as f:
        f.write(draft(charts["dusk"], charts["dawn"], full=True, bars=16, title="Dusk to Dawn"))
    story = load(story_path)
    render(story)
    master_all(story, ["loud", "360"], os.path.join(folder, "out"))
    failed = check(story).failed
    print(f"\nThe engine works. Listen to {os.path.join(folder, 'out')}, then try your own songs." if not failed else "\nIt ran, but some checks failed. See above.")
    return 1 if failed else 0
