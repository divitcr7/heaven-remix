"""Finish the mix: a loud stereo version and a version that surrounds you on headphones."""

import json
import multiprocessing
import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from pedalboard import HighpassFilter, LowpassFilter, PeakFilter
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from scipy.signal import fftconvolve, resample_poly

from .audio import SR, db, fx, read, write, write_m4a
from .render import BUSES

LOUD, AROUND = -10.5, -11.0                                      # LUFS
CEILING = -1.05                                                  # dB true peak, so nothing crackles after encoding


def true_peak(x):
    """Peak level between the samples (4x oversampled), one value per sample."""
    out = np.zeros(len(x), "float32")
    for c in (0, 1):
        for i in range(0, len(x), SR * 30):                      # in blocks, to stay light on memory
            a, b = max(0, i - 64), min(len(x), i + SR * 30 + 64)
            up = np.abs(resample_poly(x[a:b, c], 4, 1))[: 4 * (b - a)].reshape(-1, 4).max(1)
            n = min(SR * 30, len(x) - i)
            out[i : i + n] = np.maximum(out[i : i + n], up[i - a : i - a + n])
    return out


def limit(x, peaks, ceiling, look=0.004, release=0.09):
    """A look-ahead limiter that leans in gently: half fast, half slow, so it never pumps or pushes."""
    gain = np.minimum(1, db(ceiling) / np.maximum(peaks, 1e-9))
    n, r = int(look * SR) | 1, int(release * SR) | 1
    held = minimum_filter1d(gain, 2 * n + 1)
    fast = uniform_filter1d(uniform_filter1d(held, n), n)
    slow = uniform_filter1d(uniform_filter1d(minimum_filter1d(held, 2 * r + 1), r), r)
    return x * np.minimum(fast, slow * 0.5 + fast * 0.5)[:, None].astype("float32")


def air(x):
    """Low quality files stop at 16 kHz. Grow a soft new top from the highs that are left."""
    highs = fx(x, HighpassFilter(6500), HighpassFilter(6500))
    size = np.sqrt(np.maximum(0, uniform_filter1d((highs**2).mean(1), 441)))[:, None] + 1e-4
    y = np.tanh(1.6 * highs / size) * size
    y = y * y / size + y
    return fx(y, *[HighpassFilter(15000) for _ in range(4)], LowpassFilter(17500), LowpassFilter(19000)).astype("float32")


def warmth(x, amount=3.0):
    """Take the push out of the upper mids and the mud out of the low mids, then add air."""
    x = fx(x, PeakFilter(3300, -1.3, 0.8), PeakFilter(250, -1.0, 0.9))
    return x + air(x) * db(amount)


def finish(x, target, path):
    import pyloudnorm

    meter = pyloudnorm.Meter(SR)
    x = fx(x, HighpassFilter(24))
    peaks = true_peak(x)
    gain = target - meter.integrated_loudness(x)
    for _ in range(3):
        y = limit(x * db(gain), peaks * db(gain), CEILING - 0.1)
        gain += target - meter.integrated_loudness(y)
    y = limit(x * db(gain), peaks * db(gain), CEILING - 0.1)
    over = 20 * np.log10(true_peak(y).max() + 1e-9) - CEILING
    if over > 0:
        y = y * db(-over)
    if not np.isfinite(y).all():
        raise RuntimeError("the master came out broken, so it was not saved")
    write(path, y, "PCM_24")
    return float(meter.integrated_loudness(y)), float(20 * np.log10(true_peak(y).max() + 1e-9))


# ---- the version for headphones


def place(mono, degrees, height=0.0, step=2048):
    """Put a sound somewhere around the head. `degrees` may move over time: 0 is ahead, 90 is right."""
    n, t = len(mono), np.arange(len(mono))
    path = np.broadcast_to(np.asarray(degrees, float), (max(2, n // step + 2),)) if np.ndim(degrees) == 0 else degrees
    angle = np.radians(np.interp(t, np.arange(len(path)) * step, path))
    side, behind = np.sin(angle) * np.cos(np.radians(height)), np.clip(-np.cos(angle), 0, 1)
    low = fx(np.stack([mono, mono], 1), LowpassFilter(1400))[:, 0]
    high, out = mono - low, np.zeros((n, 2), "float32")
    for ear, sign in ((0, -1), (1, 1)):
        late = np.clip(t - 0.00033 * (1 - sign * side) * SR, 0, n - 1.001)
        i = late.astype(int)
        f, shade = late - i, np.clip(-sign * side, 0, 1)
        at = lambda y: y[i] * (1 - f) + y[i + 1] * f
        out[:, ear] = at(low) * (1 - 0.18 * shade) + at(high) * (1 - 0.68 * shade) * (1 - 0.28 * behind)
    return out


def pair(x, degrees, height=0.0):
    return (place(x[:, 0], -np.asarray(degrees), height) + place(x[:, 1], np.asarray(degrees), height)) * 0.75


def surround(load):
    """Bass and voice stay in front. Drums widen, synths sway, and the reverb circles slowly overhead."""
    low = load("low")
    t = np.arange(len(low) // 2048 + 2) * 2048 / SR
    out = low + pair(load("drums"), 45) + pair(load("music"), 100) + pair(load("fx"), 75)
    voice = load("vox")
    middle = np.repeat(voice.mean(1, keepdims=True), 2, 1)
    out += middle + pair(voice - middle, 120)
    wide = load("wide")
    out += (place(wide[:, 0], -110 + t * 360 / 42, 30) + place(wide[:, 1], 110 + t * 360 / 42, 30)) * 0.85
    out += pair(load("syn"), 80 + 35 * np.sin(2 * np.pi * t / 16.07), 20) * (0.85 / 0.75)
    return out + place(load("lead").mean(1), 65 * np.sin(2 * np.pi * t / 12.05), 35) * 1.1


def master(story, which, out_folder, say=print):
    """Write one finished version ('loud' or '360') as WAV, FLAC and, where possible, 320 kbps M4A."""
    folder = os.path.join(story.work, "_mix")
    load = lambda name: read(os.path.join(folder, f"{name}.wav"))
    os.makedirs(out_folder, exist_ok=True)
    x = sum(load(name) for name in BUSES) if which == "loud" else surround(load)
    label = "Loud" if which == "loud" else "360 headphones"
    base = os.path.join(out_folder, f"{story.title} ({label})")
    loudness, peak = finish(warmth(x, float(story.spec.get("air", 3))), LOUD if which == "loud" else AROUND, base + ".wav")
    write(base + ".flac", read(base + ".wav"), "PCM_24")
    m4a = write_m4a(base + ".wav", base + ".m4a")
    say(f"{base}.wav, .flac{', .m4a' if m4a else ''}  {loudness:.1f} LUFS, true peak {peak:.1f} dB")
    if not m4a:
        say("  no m4a: install ffmpeg to get one")
    return base + ".wav"


def _one(job):
    path, work, which, out_folder = job
    from .story import load

    lines = []
    return which, master(load(path, work), which, out_folder, lines.append), lines


def master_all(story, versions, out_folder, say=print):
    """Master every version at the same time, and remember where the files went."""
    done = {}
    with ProcessPoolExecutor(len(versions), mp_context=multiprocessing.get_context("spawn")) as pool:
        for which, path, lines in pool.map(_one, [(story.path, story.work, v, out_folder) for v in versions]):
            done[which] = path
            for line in lines:
                say(line)
    marks = os.path.join(story.work, "_mix", "marks.json")
    with open(marks) as f:
        data = json.load(f)
    data["files"] = done
    with open(marks, "w") as f:
        json.dump(data, f)
    return list(done.values())
