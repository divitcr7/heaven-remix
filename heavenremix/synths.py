"""Warm analog style synths, built from raw saw waves. They never play a preset part: every note comes
from the chords of the songs being joined."""

import re

import numpy as np
from pedalboard import Chorus, LadderFilter
from scipy.ndimage import uniform_filter1d

from .audio import SR, fade, fx, put

NOTES = "C C# D Eb E F F# G Ab A Bb B".split()
_ALIASES = {"DB": "C#", "D#": "Eb", "GB": "F#", "G#": "Ab", "A#": "Bb", "CB": "B", "E#": "F", "FB": "E", "B#": "C"}


def pitch_class(name):
    key = name[0].upper() + name[1:]
    key = _ALIASES.get(key.upper(), key)
    if key not in NOTES:
        raise ValueError(f"'{name}' is not a note")
    return NOTES.index(key)


def parse_chord(chord):
    """'F#m' -> (6, True). Only plain major and minor chords, which is all the synths need."""
    match = re.fullmatch(r"([A-Ga-g][#b]?)(m?)", chord.strip())
    if not match:
        raise ValueError(f"'{chord}' is not a chord. Write C, F#m, Bb and so on.")
    return pitch_class(match[1]), bool(match[2])


def name_chord(root, minor):
    return NOTES[root % 12] + ("m" if minor else "")


def shift_chord(chord, semitones):
    root, minor = parse_chord(chord)
    return name_chord(root + semitones, minor)


def parse_tune(text):
    """'E5:2 F#5:1 r:1' -> [(76, 2.0), (78, 1.0), (None, 1.0)]. Lengths are in beats, r is a rest."""
    tune = []
    for word in str(text).split():
        match = re.fullmatch(r"([A-Ga-g][#b]?)(-?\d):([\d.]+)|[rR]:([\d.]+)", word)
        if not match:
            raise ValueError(f"'{word}' is not a note. Write E5:2 for two beats of E5, or r:1 for a one beat rest.")
        if match[4]:
            tune.append((None, float(match[4])))
        else:
            tune.append((12 * (int(match[2]) + 1) + pitch_class(match[1]), float(match[3])))
    return tune


def hertz(midi):
    return 440 * 2 ** ((np.asarray(midi, float) - 69) / 12)


def saw(frequency, phase=0.0):
    """A saw wave with its corners rounded (polyBLEP), so it stays smooth up high."""
    step = frequency / SR
    p = (np.cumsum(step) + phase) % 1
    y = 2 * p - 1
    a, b = p < step, p > 1 - step
    t = p[a] / step[a]
    y[a] -= 2 * t - t * t - 1
    t = (p[b] - 1) / step[b]
    y[b] -= t * t + 2 * t + 1
    return y.astype("float32")


def sweep(x, start_hz, end_hz, resonance=0.2, steps=None):
    """A ladder filter that slowly opens or closes across x."""
    steps = steps or int(np.clip(len(x) / SR / 2, 8, 40))
    size, overlap = len(x) // steps + 1, 512
    out = np.zeros_like(x)
    for i in range(steps):
        a = i * size
        if a >= len(x):
            break
        b, before = min(len(x), a + size + overlap), max(0, a - 4096)
        cutoff = start_hz * (end_hz / start_hz) ** (i / max(1, steps - 1))
        y = fx(x[before:b], LadderFilter(mode=LadderFilter.Mode.LPF24, cutoff_hz=float(cutoff), resonance=resonance, drive=1.4))[a - before :].copy()
        if i:
            ramp = np.linspace(0, 1, overlap)[: len(y), None]
            y[:overlap] *= ramp
        if b - a > size:
            y[size:] *= np.linspace(1, 0, b - a - size)[:, None]
        out[a:b] += y
    return out


def pump(x, beat_times, depth=0.4):
    """Let x breathe with the kick."""
    if not depth:
        return x
    t = np.arange(len(x)) / SR
    k = np.clip(np.searchsorted(beat_times, t, side="right") - 1, 0, len(beat_times) - 2)
    p = np.clip((t - beat_times[k]) / (beat_times[k + 1] - beat_times[k]), 0, 1)
    return x * (1 - depth * np.exp(-p * 5.5) * np.minimum(1, p * 60 + 0.3))[:, None].astype("float32")


def _pad_note(midi, samples, rng):
    t = np.arange(samples) / SR
    out = np.zeros((samples, 2), "float32")
    for detune in (-0.09, -0.03, 0.04, 0.1):                     # four slightly wrong copies are what makes it warm
        wobble = detune + 0.02 * np.sin(2 * np.pi * (0.13 + 0.1 * rng.random()) * t + rng.random() * 6)
        y, side = saw(hertz(midi + wobble), rng.random()), 0.5 + detune * 4.2
        out[:, 0] += y * (1 - side) ** 0.5
        out[:, 1] += y * side**0.5
    return out / 4


def runs(chords):
    """['Am','Am','C'] -> [('Am', 0, 2), ('C', 2, 1)]"""
    out = []
    for i, chord in enumerate(chords):
        if out and out[-1][0] == chord:
            out[-1][2] += 1
        else:
            out.append([chord, i, 1])
    return out


def pad(chords, times, center=62, bright=False, seed=0):
    """Held chords, one name per beat. Each chord moves to the closest shape of the next, like a pianist would."""
    rng = np.random.default_rng(seed)
    out = np.zeros((int((times[-1] - times[0] + 1.2) * SR), 2), "float32")
    previous = None
    for chord, i, length in runs(chords):
        root, minor = parse_chord(chord)
        tones = (root, (root + (3 if minor else 4)) % 12, (root + 7) % 12)
        voices = []
        for j, tone in enumerate(tones):
            near = previous[j] if previous else center - 4 + j * 4
            voices.append(min((m for m in range(center - 9, center + 11) if m % 12 == tone), key=lambda m: abs(m - near)))
        previous = voices
        notes = sorted(voices) + [min(voices) + 12] + ([(root + 14) % 12 + 72] if bright else [])
        seconds = times[i + length] - times[i] + 0.45
        x = sum(_pad_note(m, int(seconds * SR), rng) for m in notes) / len(notes)
        put(out, fade(x, 0.18, 0.45), times[i] - times[0])
    return out


def arp(chords, times, per_beat=4, low=60, pattern=(0, 2, 1, 3, 2, 4, 3, 5)):
    """Plucked notes running up and down the chord, bouncing between left and right."""
    out = np.zeros((int((times[-1] - times[0] + 1) * SR), 2), "float32")
    k, rng = 0, np.random.default_rng(len(chords) + low)         # nobody plays every note equally hard or exactly on the grid
    for i, chord in enumerate(chords):
        root, minor = parse_chord(chord)
        base = low + (root - low) % 12
        base -= 12 if base > low + 7 else 0
        ladder = (base, base + (3 if minor else 4), base + 7, base + 12, base + (15 if minor else 16), base + 19)
        step = (times[i + 1] - times[i]) / per_beat
        n = int(max(0.16, step * 1.7) * SR)
        shape = np.exp(-np.arange(n) / SR / 0.1) * np.minimum(1, np.arange(n) / 90)
        for j in range(per_beat):
            f = np.full(n, float(hertz(ladder[pattern[k % len(pattern)]])))
            y = (saw(f) + saw(f * 1.004, 0.3)) * shape * (1.0 if j == 0 else 0.66) * rng.uniform(0.78, 1.1)
            late = 0.0 if j == 0 else rng.uniform(0, 0.007)
            side = 0.5 + 0.34 * (-1) ** k
            put(out, np.stack([y * (1 - side) ** 0.5, y * side**0.5], 1).astype("float32"), times[i] - times[0] + j * step + late)
            k += 1
    return out


def lead(tune, beat_at, glide=0.07):
    """One singing line. `beat_at` turns a beat number into seconds, so it follows a moving tempo."""
    total = sum(length for _, length in tune)
    n = int((beat_at(total) + 0.4) * SR)
    pitch, gate, i, beat, last = np.zeros(n), np.zeros(n), 0, 0.0, None
    rng = np.random.default_rng(len(tune))
    first = next((m for m, _ in tune if m is not None), 69)
    for midi, length in tune:
        beat += length
        j = int(beat_at(beat) * SR)
        if midi is not None:
            pitch[i:j], last = midi, midi
            stop = max(i, j - int(0.03 * SR))
            t = np.arange(stop - i) / SR                         # each note leans in a little and then lets go
            gate[i:stop] = rng.uniform(0.82, 1.0) * (0.7 + 0.3 * np.exp(-t / 0.9)) * np.minimum(1, 0.55 + t * 5)
        else:
            pitch[i:j] = last if last is not None else first
        i = j
    pitch[i:] = last if last is not None else first
    k = int(glide * SR)
    pitch = uniform_filter1d(uniform_filter1d(pitch, k), k)
    t = np.arange(n) / SR
    pitch = pitch + 0.12 * np.sin(2 * np.pi * 5.1 * t) * uniform_filter1d(gate, int(0.6 * SR))
    gate = uniform_filter1d(gate, int(0.03 * SR))
    y = (saw(hertz(pitch)) + 0.8 * saw(hertz(pitch + 0.08), 0.4) + 0.6 * saw(hertz(pitch - 12), 0.7)) * gate
    y = np.stack([y, y], 1).astype("float32") * 0.3
    return fx(y, Chorus(rate_hz=0.6, depth=0.15, mix=0.35))


def riser(seconds, seed=5):
    n = int(seconds * SR)
    noise = np.random.default_rng(seed).standard_normal((n, 2)).astype("float32") * 0.2
    return sweep(noise, 300, 9000, 0.35) * (np.linspace(0, 1, n) ** 2.2)[:, None].astype("float32")


def boom(seconds=3.5):
    t = np.arange(int(seconds * SR)) / SR
    y = np.sin(2 * np.pi * (38 * t + 14 * (1 - np.exp(-t * 9)) / 1.5)) * np.exp(-t * 1.6)
    return np.stack([y, y], 1).astype("float32") * 0.8


def smear(x, stretch, window=0.38, seed=1):
    """Stretch a short held note into a long, still cloud. This is how one voice becomes a choir."""
    rng = np.random.default_rng(seed)
    size = int(window * SR) // 2 * 2
    hop = size // 2
    shape = (1 - np.linspace(-1, 1, size) ** 2) ** 1.25
    count = int(len(x) * stretch / hop)
    out = np.zeros((count * hop + size, 2), "float32")
    x = np.pad(x, ((0, size), (0, 0)))
    for i in range(count):
        p = int(i * hop / stretch)
        spectrum = np.fft.rfft(x[p : p + size] * shape[:, None], axis=0)
        spectrum = np.abs(spectrum) * np.exp(2j * np.pi * rng.random((len(spectrum), 2)))
        out[i * hop : i * hop + size] += (np.fft.irfft(spectrum, size, axis=0) * shape[:, None]).astype("float32")
    return out
