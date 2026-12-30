"""Bend audio onto a new set of beats, and change its key, without losing the timing.

High quality stretchers drift: they come back a few milliseconds early or late, which is enough to
make two drum kits flam. So every stretch is run twice, once with the music and once with a row of
clicks. The clicks show where time really went, and the music is corrected by exactly that much.
"""

import numpy as np
from pedalboard import time_stretch
from scipy.ndimage import map_coordinates

from .audio import SR

_measured = {}


def _run(x, rate, shift):
    return time_stretch(x.T.copy(), SR, stretch_factor=rate, pitch_shift_in_semitones=shift, high_quality=True).T


def _where_clicks_land(length, rate, shift, clicks, expected):
    track = np.zeros((length, 2), "float32")
    for t in clicks:
        i = int(t * SR)
        track[i : i + 60] = 0.9
    heard = np.abs(_run(track, rate, shift)[:, 0])
    reach = int(0.09 * SR)
    found = []
    for t in expected:
        i = int(t * SR)
        a = max(0, i - reach)
        window = heard[a : i + reach]
        found.append((a + int(window.argmax())) / SR if len(window) and window.max() > 0.02 else np.nan)
    return np.array(found)


def bend(x, source, target, shift=0.0):
    """Move the moments `source` (seconds inside x) onto the moments `target` (seconds in the result)."""
    source, target = np.asarray(source, float), np.asarray(target, float)
    rates = np.diff(source) / np.diff(target)
    out_length = int(round(target[-1] * SR))
    if np.allclose(rates, 1, atol=1e-5) and shift == 0 and abs(source[0] - target[0]) < 1e-6:
        return x[:out_length]
    if shift == 0 and np.abs((source - source[0]) - (target - target[0])).max() < 0.003 and source[0] >= target[0]:
        i = int(round((source[0] - target[0]) * SR))             # already in time: the untouched recording always sounds best
        if len(x) - i >= out_length:
            return x[i : i + out_length]
    head = int(0.5 * SR)                                         # room for the stretcher to warm up and ring out
    padded = np.pad(x, ((head, head), (0, 0)))
    steady = np.ptp(rates) < 1e-4
    if steady:
        rate = float(rates.mean())
    else:
        t = np.arange(len(padded)) / SR - 0.5
        rate = rates[np.clip(np.searchsorted(source, t, side="right") - 1, 0, len(rates) - 1)].astype("float64")
    first, last = (rate, rate) if steady else (rate[0], rate[-1])

    def ideal(t):                                                # where a moment of the padded input should come out
        t = np.asarray(t, float) - 0.5
        y = np.interp(t, source, target)
        y = np.where(t < source[0], target[0] + (t - source[0]) / first, y)
        return np.where(t > source[-1], target[-1] + (t - source[-1]) / last, y)

    origin = float(ideal(0.0))
    pitch = float(shift)
    seconds = len(padded) / SR
    short = steady and seconds < 6
    if short:                                                    # short steady pieces share one measurement at nearly the same speed
        key = (round(first, 2), pitch)
    else:
        key = (round(first, 5), round(last, 5), len(rates), pitch, round(seconds, 2))
    if key not in _measured:
        length = 8 * SR if short else len(padded)
        clicks = np.arange(0.25, length / SR - 0.2, 0.25 if length < 20 * SR else 0.5)
        speed = key[0] if short else rate
        expected = clicks / speed if short else ideal(clicks) - origin
        landed = _where_clicks_land(length, speed, pitch, clicks, expected)
        good = ~np.isnan(landed)
        _measured[key] = (expected[good], landed[good] - expected[good])
    expected, drift = _measured[key]
    if len(expected) > 6:                                        # one stray reading must not bend the music
        smooth = np.convolve(np.pad(drift, 2, mode="edge"), np.ones(5) / 5, mode="valid")
        drift = np.where(np.abs(drift - np.median(drift)) > 0.02, np.median(drift), smooth)
    stretched = _run(padded, rate, pitch)
    want = np.arange(out_length) / SR - origin
    take = np.clip((want + np.interp(want, expected, drift)) * SR, 0, len(stretched) - 2)
    return np.stack([map_coordinates(stretched[:, c], [take], order=3, mode="nearest") for c in (0, 1)], 1).astype("float32")


def repitch(x, shift):
    """Change the key only."""
    seconds = len(x) / SR
    return x if shift == 0 else bend(x, [0, seconds], [0, seconds], shift)
