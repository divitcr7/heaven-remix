"""Listen to a song: find its beats, bars, chords, key, energy and best loops, and write them down.

The result is `chart.json` next to the separated parts. Everything later (synths, loops, the crossing)
reads that chart, so nothing in a remix is ever placed or tuned by guesswork.
"""

import json
import os
import warnings

import numpy as np
from pedalboard import HighpassFilter, LowpassFilter
from scipy.ndimage import gaussian_filter1d, median_filter, uniform_filter1d

from .audio import SR, fx, level, read
from .separate import separate
from .synths import NOTES, name_chord

HOP, LOW_SR = 64, 22050
FRAMES = LOW_SR / HOP
MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
CHORDS = [(root, minor) for root in range(12) for minor in (False, True)]


def _mono(x):
    import librosa

    return librosa.resample(x.mean(1), orig_sr=SR, target_sr=LOW_SR)


def _onsets(x):
    import librosa

    return librosa.onset.onset_strength(y=_mono(x), sr=LOW_SR, hop_length=HOP)


def _pulse(onsets, start, stop, tempos, per_beat):
    """How strongly a stretch of music pulses at each tempo, and where the pulse sits."""
    a, b = int(start * FRAMES), int(stop * FRAMES)
    s = onsets[a:b]
    if len(s) < 100:
        return np.zeros(len(tempos), complex)
    s = (s - s.mean()) * np.hanning(len(s))
    t = np.arange(a, a + len(s)) / FRAMES
    return np.exp(-2j * np.pi * np.outer(np.atleast_1d(tempos) * per_beat / 60, t)) @ s / (np.abs(s).sum() + 1e-9)


def find_tempos(onsets, seconds, bpm=None):
    """Tempo for every part of the song: [(start, stop, bpm)]. Songs that switch beats get more than one."""
    tempos = np.arange(min(68, bpm - 3) if bpm else 68, max(172, bpm + 3) if bpm else 172, 0.5)
    hop, width = 4.0, 16.0
    starts = np.arange(0, max(hop, seconds - width / 2), hop)
    score = np.zeros((len(starts), len(tempos)))
    for i, a in enumerate(starts):
        for per_beat, weight in ((1, 1.0), (2, 0.8), (4, 0.5)):
            score[i] += weight * np.abs(_pulse(onsets, a, min(seconds, a + width), tempos, per_beat))
    score *= np.exp(-0.5 * (np.log2(tempos / 112) / 0.75) ** 2)
    if bpm:
        near = np.abs(tempos - bpm) < 2.5
        score[:, ~near] = 0
    score /= score.max() + 1e-9
    distance = np.abs(np.subtract.outer(tempos, tempos))
    cost = np.where(distance <= 0.5, distance * 0.02, 0.9)       # changing tempo has to be worth it
    best, back = score[0].copy(), []
    for row in score[1:]:
        options = best[None, :] - cost
        back.append(options.argmax(1))
        best = options.max(1) + row
    path = [int(best.argmax())]
    for row in back[::-1]:
        path.append(int(row[path[-1]]))
    path = tempos[path[::-1]]
    parts = [[0.0, seconds, [path[0]]]]
    for i in range(1, len(path)):
        if abs(path[i] - path[i - 1]) > 1.5:
            parts[-1][1] = float(starts[i] + width / 2 - hop / 2)
            parts.append([parts[-1][1], seconds, []])
        parts[-1][2].append(path[i])
    parts = [p for p in parts if p[1] - p[0] >= 14] or [[0.0, seconds, list(path)]]
    parts[0][0], parts[-1][1] = 0.0, seconds
    for p, q in zip(parts, parts[1:]):
        p[1] = q[0]
    def clear(part):                                             # how plainly this part pulses at its own tempo
        a, b, values = part
        q = [float(np.median(values))]
        return np.median([abs(_pulse(onsets, w, min(b, w + width), q, 2)[0]) for w in np.arange(a, max(a + 1, b - width / 2), hop)])

    strength = [clear(p) for p in parts]
    while len(parts) > 1 and min(strength) < 0.5 * max(strength):   # a part with no real beat keeps its neighbour's tempo
        i = int(np.argmin(strength))
        j = i - 1 if i and (i == len(parts) - 1 or strength[i - 1] >= strength[i + 1]) else i + 1
        parts[j][0], parts[j][1] = min(parts[i][0], parts[j][0]), max(parts[i][1], parts[j][1])
        del parts[i], strength[i]
    exact = []
    for a, b, values in parts:
        rough = float(np.median(values))
        fine = np.arange(rough * 0.988, rough * 1.012, 0.02)
        total = np.zeros(len(fine))
        for w in np.arange(a, max(a + 1, b - 24), 12):           # windows, so a drifting song still adds up
            total += np.abs(_pulse(onsets, w, min(b, w + 32), fine, 2))
        exact.append((a, b, float(fine[total.argmax()])))
    return exact


def _steady_line(centres, phases, reach=0.012):
    """Most songs are made on a computer and never drift. Then the clear parts know the beat of the unclear
    parts better than those do themselves, for example under a sung opening without drums."""
    slopes = np.subtract.outer(phases, phases)[np.triu_indices(len(phases), 4)] / np.subtract.outer(centres, centres)[np.triu_indices(len(centres), 4)]
    slope = np.median(slopes)
    start = np.median(phases - slope * centres)
    near = np.abs(phases - slope * centres - start) < reach
    if near.mean() < 0.7:
        return None
    return np.poly1d(np.polyfit(centres[near], phases[near], 1))(centres)


def _track_pulse(onsets, a, b, bpm):
    """Times of every eighth note between a and b, following slow drift."""
    eighth = 30 / bpm
    centres, phases, weights = [], [], []
    for w in np.arange(a, max(a + 1, b - 6), 3.0):
        stop = min(b, w + 14)
        z = _pulse(onsets, w, stop, [bpm], 2)[0]
        centres.append((w + stop) / 2)
        phases.append((-np.angle(z) / 2 / np.pi) * eighth)
        weights.append(abs(z))
    strong = np.array(weights) > 0.35 * np.max(weights)          # quiet windows guess, so let their neighbours decide
    centres, phases = np.array(centres)[strong], np.unwrap(np.array(phases)[strong], period=eighth)
    if len(phases) > 4:
        steady = _steady_line(centres, phases)
        if steady is not None:
            ends = np.array([a - 10, b + 10])
            centres, phases = ends, np.poly1d(np.polyfit(centres, steady, 1))(ends)
        else:
            phases = median_filter(phases, 5, mode="nearest")
            phases = gaussian_filter1d(phases, 1.0, mode="nearest")
    k = np.arange(int(np.floor((a - phases[0]) / eighth)) - 1, int((b - phases[-1]) / eighth) + 3)
    raw = k * eighth
    return raw + np.interp(raw, centres, phases)


def attack_lag(times, drums):
    """How far the drum hits really are from a row of times, in seconds. None if nothing hits there clearly."""
    hop = SR // 1000
    n = len(drums) // hop
    energy = (np.diff(drums, axis=0, prepend=drums[:1])[: n * hop] ** 2).mean(1).reshape(-1, hop).mean(1)
    loud = 10 * np.log10(np.maximum(0, uniform_filter1d(energy, 4)) + 1e-9)
    rise = np.maximum(0, loud[6:] - loud[:-6])                   # how much louder it gets within 6 ms
    rise = np.where(loud[6:] > np.percentile(loud, 60), rise, 0)
    lags = np.arange(-60, 61)
    spots = np.round(np.asarray(times) * SR / hop).astype(int) - 3
    spots = spots[(spots > 80) & (spots < len(rise) - 80)]
    if not len(spots):
        return None
    average = uniform_filter1d(rise[spots[:, None] + lags].mean(0), 5)
    if average.max() < 2.0 * np.median(average) + 0.2:
        return None
    return float(lags[average.argmax()] * hop / SR)


def _chroma(x, hop=512, low=False):
    import librosa

    y = _mono(fx(x, LowpassFilter(260)) if low else x)
    if low:
        return librosa.feature.chroma_cqt(y=y, sr=LOW_SR, hop_length=hop, fmin=32.7, n_octaves=3)
    return librosa.feature.chroma_cqt(y=y, sr=LOW_SR, hop_length=hop)


def _between(frames, a, b, rate):
    i = max(0, int(a * rate))
    return frames[..., i : max(i + 1, int(b * rate))].mean(-1)


def _bar_starts(eighths, drums, chroma, chroma_rate, bar_at=None):
    """Which of the eight eighth notes in a bar is the first one."""
    if bar_at is not None:
        return int(np.argmin(np.abs(eighths - bar_at))) % 8
    kick = np.abs(fx(drums, LowpassFilter(110)).mean(1))
    snare = np.abs(fx(drums, HighpassFilter(1500)).mean(1))
    marks = np.zeros((3, 8))
    count = np.zeros(8)
    for i, t in enumerate(eighths[:-4]):
        if t < 1.5 or t > len(drums) / SR - 2:
            continue
        gap = eighths[i + 1] - t
        before, after = _between(chroma, t - 2 * gap, t - 0.02, chroma_rate), _between(chroma, t + 0.03, t + 2 * gap, chroma_rate)
        change = 1 - before @ after / (np.linalg.norm(before) * np.linalg.norm(after) + 1e-9)
        window = slice(int((t - 0.015) * SR), int((t + 0.08) * SR))
        marks[:, i % 8] += (change, kick[window].max(initial=0), snare[window].max(initial=0))
        count[i % 8] += 1
    marks = marks / np.maximum(count, 1)
    marks = (marks - marks.mean(1, keepdims=True)) / (marks.std(1, keepdims=True) + 1e-9)
    change, kick, snare = marks
    backbeat = np.array([max(snare[(s + 2) % 8] + snare[(s + 6) % 8], 1.6 * snare[(s + 4) % 8]) / 2 - snare[s] for s in range(8)])
    return int(np.argmax(1.2 * change + 0.7 * kick + 0.5 * backbeat))


def find_bars(parts, onsets, drums, chroma, chroma_rate, bar_at=None):
    """Four beat times for every bar of the song."""
    bars = []
    for a, b, bpm in parts:
        eighths = _track_pulse(onsets, a, b, bpm)                 # found a little late, because a hit takes time to build up
        eighths = eighths + (attack_lag(eighths, drums) or 0.0)
        first = _bar_starts(eighths, drums, chroma, chroma_rate, bar_at if bar_at is not None and a <= bar_at < b else None)
        beats = eighths[first::2]
        rows = beats[: len(beats) // 4 * 4].reshape(-1, 4)
        length = 240 / bpm
        rows = [np.maximum(r, 0) for r in rows if r[0] >= a - 0.05 and r[0] + length <= b + 0.25]
        if bars and rows:                                        # a beat switch: bridge the gap with one uneven bar
            end_of_last = bars[-1][0] + (bars[-1][3] - bars[-1][0]) * 4 / 3
            while rows and rows[0][0] < end_of_last - 0.35 * length:
                rows = rows[1:]
            if rows and rows[0][0] - end_of_last > 0.3 * length:
                bars.append(np.linspace(end_of_last, rows[0][0], 5)[:4])
        bars += rows
    return np.array(bars)


def find_key(chroma):
    profile = chroma.mean(1)
    scores = []
    for root in range(12):
        scores.append((np.corrcoef(np.roll(MAJOR, root), profile)[0, 1], root, False))
        scores.append((np.corrcoef(np.roll(MINOR, root), profile)[0, 1], root, True))
    return max(scores)[1:]


def _scale_chords(key):
    root, minor = key
    if minor:
        steps = ((0, True), (3, False), (5, True), (7, True), (8, False), (10, False), (7, False))
    else:
        steps = ((0, False), (2, True), (4, True), (5, False), (7, False), (9, True))
    return {((root + s) % 12, m) for s, m in steps}


def find_chords(beats, music, key):
    """One chord per beat. A change has to be clearly heard before it is believed."""
    rate = LOW_SR / 256
    full, bass = _chroma(music, 256), _chroma(music, 256, low=True)
    home = _scale_chords(key)
    rows = []
    for i, t in enumerate(beats):
        end = beats[i + 1] if i + 1 < len(beats) else t + (t - beats[i - 1])
        c = _between(full, t + 0.03, end - 0.02, rate)
        c = c / (np.linalg.norm(c) + 1e-9)
        b = _between(bass, t + 0.03, end - 0.02, rate)
        b = b / (b.max() + 1e-9)
        quiet = level(music[int(t * SR) : int(end * SR)]) < -48
        rows.append([0 if quiet else sum(c[(r + k) % 12] for k in ((0, 3, 7) if m else (0, 4, 7))) - 0.35 * c.sum() + 0.3 * b[r] + 0.32 * ((r, m) in home) for r, m in CHORDS])
    rows = np.array(rows)
    best, back = rows[0].copy(), []
    for i, row in enumerate(rows[1:], 1):
        price = 0.45 if i % 4 == 0 else (0.62 if i % 2 == 0 else 0.85)   # changes like to land on the bar
        j = best.argmax()
        stay = best >= best[j] - price
        back.append(np.where(stay, np.arange(len(CHORDS)), j))
        best = np.where(stay, best, best[j] - price) + row
    path = [int(best.argmax())]
    for row in back[::-1]:
        path.append(int(row[path[-1]]))
    return [name_chord(*CHORDS[k]) for k in path[::-1]]


def level_ride(x, target=-16.5, strength=0.72):
    """A slow hand on the fader (dB, ten values a second) so no part of a song is left too quiet."""
    k, hop = fx(x, HighpassFilter(90)), int(0.1 * SR)
    n = len(x) // hop
    power = (k[: n * hop] ** 2).mean(1).reshape(-1, hop).mean(1)
    loudness = 10 * np.log10(uniform_filter1d(power, 100, mode="nearest") + 1e-9)
    return gaussian_filter1d(np.clip(strength * (target - loudness), -5, 9.5), 35, mode="nearest")


def phrases(voice, quietest=-40):
    """[(start, stop)] for every sung or rapped phrase."""
    hop = int(0.05 * SR)
    n = len(voice) // hop
    loud = 10 * np.log10((voice[: n * hop] ** 2).mean(1).reshape(-1, hop).mean(1) + 1e-12) > quietest
    out = []
    for i in np.flatnonzero(loud):
        if out and i * 0.05 - out[-1][1] <= 0.45:
            out[-1][1] = (i + 1) * 0.05
        else:
            out.append([i * 0.05, (i + 1) * 0.05])
    return [(round(a, 2), round(b, 2)) for a, b in out if b - a > 0.3]


def best_loops(chart, stem, others, sizes=(4, 8), count=3):
    """Bars where one part plays alone enough to be looped cleanly: strong here, and little bleeding in."""
    levels = {k: np.array(v) for k, v in chart["levels"].items()}
    typical = np.percentile(levels[stem], 75)
    found = []
    for size in sizes:
        for a in range(0, len(levels[stem]) - size + 1):
            part = levels[stem][a : a + size]
            if part.min() < typical - 6:
                continue
            found.append((float(part.mean() - 0.6 * part.std() - sum(w * max(0, levels[o][a : a + size].mean() + 45) for o, w in others.items())) + 0.05 * size - 0.4 * (a % 4 != 0), a, size))
    found.sort(reverse=True)
    picked = []
    for _, a, size in found:
        if all(a + size <= p or p + q <= a for p, q in picked):
            picked.append((a, size))
        if len(picked) == count:
            break
    return picked


def listen(song_file, name, work="work", bpm=None, bar_at=None, model="htdemucs_ft", say=print):
    """Do all of the above and save it. Returns the chart."""
    warnings.filterwarnings("ignore")
    folder = os.path.join(work, name)
    os.makedirs(folder, exist_ok=True)
    say(f"{name}: splitting into parts")
    separate(song_file, folder, model, say)
    parts = {s: read(os.path.join(folder, f"{s}.wav")) for s in ("vocals", "drums", "bass", "other", "rest")}
    whole = sum(parts.values())
    seconds = len(whole) / SR
    say(f"{name}: finding the beat")
    onsets = _onsets(parts["drums"])
    onsets = onsets + 0.5 * _onsets(parts["other"])[: len(onsets)]
    music = parts["bass"] + parts["other"]
    chroma, chroma_rate = _chroma(music), LOW_SR / 512
    tempos = find_tempos(onsets, seconds, bpm)
    bars = find_bars(tempos, onsets, parts["drums"], chroma, chroma_rate, bar_at)
    beats = bars.reshape(-1)
    say(f"{name}: finding the chords")
    key = find_key(chroma)
    chords = find_chords(beats, music, key)
    edges = np.append(bars[:, 0], bars[-1, 0] + (bars[-1, 3] - bars[-1, 0]) * 4 / 3)
    slices = [slice(int(a * SR), int(b * SR)) for a, b in zip(edges, edges[1:])]
    chart = dict(
        name=name, file=os.path.abspath(song_file), seconds=seconds, bpm=round(max(tempos, key=lambda p: p[1] - p[0])[2], 3), key=name_chord(*key),
        tempos=[[round(a, 2), round(b, 2), round(q, 3)] for a, b, q in tempos], bars=np.round(bars, 5).tolist(), end=float(edges[-1]), chords=chords,
        levels={s: [round(max(-80, level(parts[s][w])), 1) for w in slices] for s in ("vocals", "drums", "bass", "other")},
        whole=[round(max(-80, level(whole[w])), 1) for w in slices], phrases=phrases(parts["vocals"]),
    )
    chart["loops"] = dict(
        beat=best_loops(chart, "drums", {"vocals": 0.15}),
        music=best_loops(chart, "other", {"vocals": 0.35}),
        bass=best_loops(chart, "bass", {}),
    )
    np.save(os.path.join(folder, "ride.npy"), level_ride(whole))
    with open(os.path.join(folder, "chart.json"), "w") as f:
        json.dump(chart, f)
    return chart


def clock(seconds):
    return f"{int(seconds // 60)}:{seconds % 60:04.1f}"


def describe(chart, step=4):
    """The chart as a page a person (or an agent) can read."""
    out = [f"{chart['name']}   {clock(chart['seconds'])} long   {chart['bpm']:.2f} bpm   key {chart['key']}   {len(chart['bars'])} bars"]
    if len(chart["tempos"]) > 1:
        out.append("tempo changes: " + ", ".join(f"{clock(a)} to {clock(b)} at {q:.2f}" for a, b, q in chart["tempos"]))
    out.append(f"{'bar':>4} {'time':>6}  {'chords, one group per bar':44} voice drums  bass music  total")
    bars, chords, levels = chart["bars"], chart["chords"], chart["levels"]
    for b in range(0, len(bars), step):
        groups = []
        for k in range(b, min(b + step, len(bars))):
            row = chords[k * 4 : k * 4 + 4]
            groups.append("/".join(dict.fromkeys(row)))
        mean = lambda v: np.mean(v[b : b + step])
        out.append(f"{b:4d} {clock(bars[b][0]):>6}  {' '.join(f'{g:10}' for g in groups):44} {mean(levels['vocals']):5.0f} {mean(levels['drums']):5.0f} {mean(levels['bass']):5.0f} {mean(levels['other']):5.0f}  {mean(chart['whole']):5.0f}")
    for what, found in chart["loops"].items():
        out.append(f"clean {what} loops: " + (", ".join(f"bars {a} to {a + n} ({clock(bars[a][0])})" for a, n in found) or "none"))
    return "\n".join(out)


def hum(folder, chart, bar, count, step=0.5, low=62, high=88):
    """The strongest melody notes in a stretch of the song, to help write down its tune."""
    import librosa

    bars = chart["bars"]
    x = read(os.path.join(folder, "other.wav"), bars[bar][0], bars[min(bar + count, len(bars) - 1)][0] + 0.5)
    y = librosa.effects.harmonic(_mono(x), margin=2)
    c = np.abs(librosa.cqt(y, sr=LOW_SR, hop_length=256, fmin=librosa.midi_to_hz(low - 12), n_bins=high - low + 36))
    size, rate = high - low, LOW_SR / 256
    s = c[12 : 12 + size]
    for lag, weight in ((12, 0.6),):                             # an overtone of a lower note is not the tune
        s = np.maximum(0, s - weight * c[12 - lag : 12 - lag + size])
    beats = np.array(bars).reshape(-1)[bar * 4 : (bar + count) * 4 + 1] - bars[bar][0]
    lines = []
    for i in range(int((len(beats) - 1) / step)):
        a, b = np.interp([i * step, (i + 1) * step], np.arange(len(beats)), beats)
        v = _between(s, a + 0.02, b, rate)
        peak = np.concatenate([[True], v[1:] >= v[:-1]]) & np.concatenate([v[:-1] >= v[1:], [True]])
        top = np.argsort(-np.where(peak, v, 0))[:3]              # a note, not the edges of the note next to it
        lines.append((i * step, [(NOTES[(low + k) % 12] + str((low + k) // 12 - 1), float(v[k] / (s.max() + 1e-9))) for k in top]))
    return lines
