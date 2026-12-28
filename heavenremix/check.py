"""Measure a finished remix. A computer cannot tell you it is beautiful, but it can tell you where it is broken.

Every check answers one question a listener would ask:
  timing     does every loop land on the beat?
  energy     does it sag, go dull or lose its drums on the way into the crossing?
  joins      does anything jump or click where one scene meets the next?
  harmony    do the added notes agree with the music underneath?
  voice      can you still hear every word, and is the crossing free of them?
  finish     is it loud, clean and safe on one small speaker?
"""

import json
import multiprocessing
import os
import warnings
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from pedalboard import HighpassFilter, LowpassFilter

from .audio import SR, fx, level, read
from .listen import attack_lag, clock

FRAMES = 22050 / 64


class Report:
    def __init__(self, say=print):
        self.rows, self.say = [], say

    def add(self, ok, text):
        self.rows.append((bool(ok), text))
        self.say(("PASS  " if ok else "FAIL  ") + text)

    def note(self, text):
        self.say("      " + text)

    @property
    def failed(self):
        return [text for ok, text in self.rows if not ok]


def _onsets(x):
    import librosa

    return librosa.onset.onset_strength(y=librosa.resample(x.mean(1), orig_sr=SR, target_sr=22050), sr=22050, hop_length=64)


def timing(story, load, report):
    drums = load("drums")
    beat = load("low") * 0.6 + drums
    for scene in story.scenes:
        for a in range(0, int(scene.bars), 16):
            beats = scene.start + scene.beats[a * 4 : (a + 16) * 4 + 1]
            if len(beats) < 17:
                continue
            i = max(0, int((beats[0] - 0.5) * SR))
            if level(drums[i : int(beats[-1] * SR)]) < -42:      # nobody is drumming
                continue
            grid = np.sort(np.concatenate([beats, (beats[1:] + beats[:-1]) / 2]))
            lag = attack_lag(grid - i / SR, beat[i : int((beats[-1] + 0.5) * SR)])
            if lag is not None:                                  # no clear beat here means nothing to be late for
                report.add(abs(lag) <= 0.015, f"timing: {scene.name}, bars {a} to {a + (len(beats) - 1) // 4}, hits land {1000 * lag:+.0f} ms from the grid")


def curves(x, hop=2.0, width=4.0):
    """Every two seconds: loudness, highs, and how hard the drums hit."""
    onsets = _onsets(x)
    body, highs = fx(x, HighpassFilter(60)), fx(x, HighpassFilter(5000), HighpassFilter(5000))
    rows = []
    for t in np.arange(0, len(x) / SR - width, hop):
        w = slice(int(t * SR), int((t + width) * SR))
        o = onsets[int(t * FRAMES) : int((t + width) * FRAMES)]
        rows.append((t + width / 2, level(body[w]), level(highs[w]), np.percentile(o, 97) - np.median(o)))
    return np.array(rows)


def energy(story, x, report, before=45.0):
    """The check that catches the dull half minute before a crossing, when the first song has run out of steam."""
    rows = curves(x)
    t = rows[:, 0]
    for i, scene in enumerate(story.scenes):
        if scene.kind != "cross":
            continue
        since = story.scenes[i - 1].start if i else 0.0           # a song's own quiet opening is not a sag
        start, stop = max(scene.start - before, (since + scene.start) / 2), scene.start + scene.length
        earlier = rows[(t > max(since, start - 90)) & (t < scene.start)]
        usual = np.percentile(earlier[:, 1:], 60, axis=0)
        inside = rows[(t >= start) & (t <= stop)]
        for name, column, limit in (("loudness", 1, 4.5), ("highs", 2, 7.5)):
            drop = usual[column - 1] - inside[:, column]
            worst = int(drop.argmax())
            report.add(drop[worst] <= limit, f"energy: {name} on the way through {scene.name} never sags (deepest {-max(0, drop[worst]):.1f} dB at {clock(inside[worst, 0])}, limit -{limit:g})")
        hits = inside[:, 3] / (usual[2] + 1e-9)
        weak, longest, run = hits < 0.4, 0, 0
        where = 0
        for k, w in enumerate(weak):
            run = run + 1 if w else 0
            if run > longest:
                longest, where = run, inside[k, 0]
        report.add(longest * 2 < 8, f"energy: the drums never fade for long through {scene.name}" + (f" (weak for {longest * 2} s around {clock(where)})" if longest else ""))
        after = rows[(t > stop + 12) & (t < stop + 50)]             # the second song may be darker by nature, so this one only tells
        if len(after) > 4:
            dark = np.median(inside[inside[:, 0] >= scene.start, 2]) - np.median(after[:, 2])
            if dark > 6:
                report.note(f"the highs fall {dark:.0f} dB once {scene.name} is over. If that feels dull, let the first song's hats carry on for a while")


def joins(story, x, voice, report):
    body = fx(x, HighpassFilter(60))
    steps = np.abs(np.diff((x - voice).sum(1)))                  # voices left out: their own consonants look like clicks
    worst, where = 0.0, 0.0
    for scene in story.scenes[1:]:
        i = int(scene.start * SR)
        jump = level(body[i : i + 3 * SR]) - level(body[i - 3 * SR : i])
        report.add(abs(jump) < 5.5, f"joins: level steps {jump:+.1f} dB into {scene.name} at {clock(scene.start)}")
    for scene in story.scenes:
        times = [scene.start] + ([scene.start + b for b in scene.beats[::4]] if scene.kind == "cross" else [])
        for t in times:
            i = int(t * SR)
            if i < 3 * SR or i > len(x) - 3 * SR:
                continue
            size = steps[i - 700 : i + 500].max() / (np.percentile(steps[i - 2 * SR : i + 2 * SR], 99.99) + 1e-9)
            if size > worst:
                worst, where = size, t
    report.add(worst < 2.4, f"joins: no clicks (worst {worst:.2f} at {clock(where)}, limit 2.4)")


_AGREE = np.array([1, -1, -0.25, 0.6, 0.7, 0.6, -0.6, 0.6, 0.7, 0.6, -0.25, -1])


def _chroma(x):
    import librosa

    c = librosa.feature.chroma_cqt(y=librosa.resample(x.mean(1), orig_sr=SR, target_sr=22050), sr=22050, hop_length=1024, norm=None)
    d = c / (c.max(0) + 1e-9)
    d = np.where(d > 0.5, d, 0)
    return d / (d.sum(0) + 1e-9)


def agreement(a, b):
    table = _AGREE[(np.arange(12)[:, None] - np.arange(12)[None]) % 12]
    x, y = _chroma(a), _chroma(b)
    n = min(x.shape[1], y.shape[1])
    return float(np.einsum("it,ij,jt->t", x[:, :n], table, y[:, :n]).mean())


def harmony(story, load, report):
    music, new, line = load("music") + load("low"), load("syn"), load("lead")
    voice = load("vox")
    sung = []
    for scene in story.scenes:
        for a in range(0, max(1, int(scene.bars)), 16):
            i, j = int((scene.start + scene.at(a)) * SR), int((scene.start + scene.at(min(a + 16, scene.bars))) * SR)
            j = min(j, i + 24 * SR)
            if j - i < 4 * SR:
                continue
            if level(voice[i:j]) > -30:
                sung.append(agreement(voice[i:j], music[i:j]))
            for name, layer in (("synths", new), ("tune", line)):
                if level(layer[i:j]) > -48:
                    score = agreement(layer[i:j], music[i:j])
                    report.add(score > 0.08, f"harmony: {name} in {scene.name}, bar {a}, agree with the music ({score:.2f})")
    if sung:
        report.note(f"for scale, the singers agree with their own music at {np.median(sung):.2f}")


def voice_free(story, voice, report):
    for scene in story.scenes:
        if scene.kind != "cross" or any(l["kind"] == "loop" and "vocals" in l["stems"] for l in scene.layers):
            continue
        a, b = scene.start + 6, scene.start + scene.length - 2
        loudest = max(level(voice[int(t * SR) : int((t + 1) * SR)]) for t in np.arange(a, max(a + 1, b), 1.0))
        report.add(loudest < -50, f"voice: {scene.name} is pure music (loudest voice {max(-120, loudest):.0f} dB)")


def words(story, load, report):
    """The new layers may glow around the singer. They may not cover the singer."""
    middle = lambda x: fx(x, HighpassFilter(400), HighpassFilter(400), LowpassFilter(4000), LowpassFilter(4000))
    voice = load("vox")
    added = load("syn") + load("lead")
    others = load("music") + load("drums") + added + load("wide")
    for scene in story.scenes:
        if scene.kind != "play":
            continue
        drops = []
        for t in np.arange(0, scene.length - 4, 8.0):
            w = slice(int((scene.start + t) * SR), int((scene.start + t + 4) * SR))
            if level(voice[w]) > -28:
                bed, clean = middle(others[w]), middle(load("music")[w] + load("drums")[w])
                drops.append((level(bed) - max(level(clean), level(middle(voice[w])) - 12), scene.start + t))
        if drops:
            worst = max(drops)
            typical = float(np.median([d for d, _ in drops]))
            report.add(typical < 5 and worst[0] < 9, f"voice: words stay on top in {scene.name} (new layers add {typical:.1f} dB behind the singer, most at {clock(worst[1])}: {worst[0]:.1f} dB)")


def finish(path, report, longest=720):
    import pyloudnorm

    x = read(path)
    seconds, mono = len(x) / SR, x.mean(1)
    loudness = pyloudnorm.Meter(SR).integrated_loudness(x)
    name = os.path.basename(path)
    report.add(np.isfinite(x).all() and np.abs(x).max() < 0.95, f"finish: {name} is clean, peak {20 * np.log10(np.abs(x).max() + 1e-9):.1f} dB")
    report.add(-12.5 < loudness < -9, f"finish: {name} is loud enough and not crushed ({loudness:.1f} LUFS)")
    report.add(level(x) - level(np.stack([mono, mono], 1)) < 3, f"finish: {name} survives one small speaker (loses {level(x) - level(np.stack([mono, mono], 1)):.1f} dB in mono)")
    report.add(seconds <= longest, f"finish: {name} runs {clock(seconds)}")
    report.add(level(x[-2205:]) < -45, f"finish: {name} fades to silence")


def _question(job):
    """Answer one of the questions, in a process of its own."""
    what, path, work, longest = job
    warnings.filterwarnings("ignore")
    from .render import BUSES
    from .story import load as load_story

    lines = []
    report = Report(lines.append)
    if what.endswith(".wav"):
        finish(what, report, longest)
        return report.rows, lines
    story = load_story(path, work)
    load = lambda name: read(os.path.join(story.work, "_mix", f"{name}.wav"))
    if what in ("energy", "joins"):
        mix = load(BUSES[0])
        for name in BUSES[1:]:
            mix += load(name)
        energy(story, mix, report) if what == "energy" else joins(story, mix, load("vox"), report)
    elif what == "voice":
        voice_free(story, load("vox"), report)
    else:
        dict(words=words, timing=timing, harmony=harmony)[what](story, load, report)
    return report.rows, lines


def check(story, say=print, longest=720, jobs=None):
    with open(os.path.join(story.work, "_mix", "marks.json")) as f:
        files = list(json.load(f).get("files", {}).values())
    questions = ["energy", "joins", "voice", "words", "timing", "harmony", *files]
    report = Report(say)
    jobs = jobs or max(1, min(4, (os.cpu_count() or 2) // 3))
    work = [(q, story.path, story.work, longest) for q in questions]
    with ProcessPoolExecutor(jobs, mp_context=multiprocessing.get_context("spawn")) as pool:
        for rows, lines in pool.map(_question, work):
            report.rows += rows
            for line in lines:
                say(line)
    say("")
    say(f"{len(report.rows) - len(report.failed)} of {len(report.rows)} checks passed")
    return report
