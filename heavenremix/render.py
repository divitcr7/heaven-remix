"""Turn a story into sound: eight buses, one file each, ready for mastering."""

import json
import multiprocessing
import os
import warnings
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from pedalboard import HighpassFilter, LowpassFilter, Pedalboard

from . import synths
from .audio import SR, db, duck, echo, fade, fx, gain_curve, hall, level, pad_end, put, read, silence, split_low, write
from .story import is_off, load, points
from .stretch import bend, repitch
from .synths import parse_chord

BUSES = ("low", "drums", "music", "vox", "wide", "syn", "lead", "fx")
LEAD_IN, TAIL = 4.0, 12.0                                        # every scene may spill this far over its edges


class Canvas:
    """The buses for one scene. Times are seconds from the start of that scene."""

    def __init__(self, scene):
        self.scene = scene
        self.bus = {name: silence(LEAD_IN + scene.length + TAIL) for name in BUSES}

    def put(self, bus, x, at, gain=0.0):
        put(self.bus[bus], x, at + LEAD_IN, gain)

    def with_room(self, bus, x, at, room=-4.0, highpass=300, tail=4):
        self.put(bus, x, at)
        self.put(bus if bus == "syn" else "wide", hall(pad_end(x, tail), highpass), at, room)


def cut(song, stem, a, b):
    """A stretch of one part of a song, with its slow level ride. Silence where the song has nothing."""
    x = read(os.path.join(song.folder, f"{stem}.wav"), max(0, a), max(0.001, b))
    x = x * db(np.interp(np.arange(len(x)) / SR + max(0, a), np.arange(len(song.ride)) * 0.1 + 0.05, song.ride))[:, None]
    before = int(round(max(0, -a) * SR))
    want = int(round((b - a) * SR))
    x = np.pad(x, ((before, max(0, want - before - len(x))), (0, 0)))
    return x[:want]


def moving_filter(x, kind, value, scene, at):
    """A high or low pass whose frequency can be drawn over the bars."""
    make = HighpassFilter if kind == "highpass" else LowpassFilter
    if isinstance(value, (int, float)):
        return fx(x, make(float(value)), make(float(value)))
    spots = np.array([[scene.at(at + b) - scene.at(at), np.log(hz)] for b, hz in value], float)
    board, out, size = Pedalboard([make(1000.0), make(1000.0)]), np.zeros_like(x), 1024
    for i in range(0, len(x), size):
        hz = float(np.exp(np.interp((i + size / 2) / SR, spots[:, 0], spots[:, 1])))
        board[0].cutoff_frequency_hz = board[1].cutoff_frequency_hz = hz
        out[i : i + size] = board(x[i : i + size].T, SR, reset=False).T
    return out


def shape(x, layer, scene, at, fade_in, fade_out):
    """Draw the layer's level over it, then soften its two ends."""
    drawn = [[scene.at(at + b) - scene.at(at), v] for b, v in layer["level"]]
    return fade(gain_curve(x, drawn), float(layer.get("fade_in", fade_in)), float(layer.get("fade_out", fade_out)))


def normal(x):
    return x * db(-level(x))


def beats_and_chords(scene, layer):
    i, n = int(round(layer["at"] * 4)), int(round(layer["for"] * 4))
    return scene.beats[i : i + n + 1], scene.chords[i : i + n]


# ---- the songs themselves


def play(canvas, songs):
    scene, spec = canvas.scene, canvas.scene.spec
    song, a, b = scene.source
    ends = float(spec.get("fade_in", 0.004)), float(spec.get("fade_out", 0.02))
    ring = float(spec.get("ring", 0))
    speed, shift = float(spec.get("speed", 1)), float(spec.get("shift", 0))
    air = {"voice": -11, "music": -15, "drums": -17, **(spec.get("air") or {})}

    def part(stem, key):
        x = cut(song, stem, a, b + ring * speed)
        if speed != 1 or shift:
            x = bend(x, [0, b - a + ring * speed], [0, scene.length + ring], shift if stem != "drums" else 0)
        x = gain_curve(x, [[scene.at(bar), v] for bar, v in points(spec.get(key), scene.bars, key)])
        return fade(x, ends[0], ring * 0.8 if ring else ends[1])

    drums = part("drums", "drums")
    low, high = split_low(drums)
    canvas.put("low", low, 0)
    canvas.put("drums", high, 0)
    canvas.put("wide", hall(pad_end(high, 5), 500, 0.6), 0, air["drums"])
    del drums, low, high
    canvas.put("low", part("bass", "bass"), 0)
    rest_low, rest = split_low(part("rest", "music"))
    canvas.put("low", rest_low, 0)
    canvas.put("music", rest, 0)
    music = part("other", "music")
    canvas.put("music", music, 0)
    canvas.put("wide", hall(pad_end(music, 5), 300), 0, air["music"])
    del music, rest
    if not is_off(spec.get("voice")):
        voice = part("vocals", "voice")
        canvas.put("vox", voice, 0)
        canvas.put("wide", hall(pad_end(voice, 5)), 0.03, air["voice"])
        pickup = float(spec.get("pickup", 0))
        if pickup:                                               # words that start just before the bar line
            x = fade(cut(song, "vocals", a - pickup, a + 0.02), 0.05, 0.02)
            canvas.put("vox", x, -pickup)
            canvas.put("wide", hall(pad_end(x, 5)), 0.03 - pickup, air["voice"])


# ---- loops

SEAM = 0.03                                                      # one bar hands over to the next just before the beat


def fit(song, stem, first_bar, beats, target, shift, tail=0.0):
    """Take beats from a song and lay them on new beats. The result starts SEAM seconds before target[0]."""
    times = song.beat_times(first_bar, beats / 4)
    first = (times[1] - times[0]) / (target[1] - target[0])
    last = (times[-1] - times[-2]) / (target[-1] - target[-2])
    x = cut(song, stem, times[0] - SEAM * first, times[-1] + tail * last)
    source = np.concatenate([[0], times - times[0] + SEAM * first, [times[-1] - times[0] + SEAM * first + tail * last]])
    result = np.concatenate([[0], target - target[0] + SEAM, [target[-1] - target[0] + SEAM + tail]])
    if not tail:
        source, result = source[:-1], result[:-1]
    return fade(bend(x, source, result, 0 if stem == "drums" else shift), SEAM, SEAM if not tail else max(SEAM, tail))


def matching_bars(song, chords, around=0.0, inside=None):
    """For a row of (chord, beats) find bars of `song` that already play that chord, or nearly.

    Staying close in key keeps the sound natural, and following on from the previous bar keeps the phrase alive.
    """
    levels = np.array(song.chart["levels"]["other"])
    typical = np.percentile(levels, 70)
    options = []
    for bar in range(len(song.bars)):
        if inside and not any(first <= bar < first + count for first, count in inside):
            continue
        row = song.chords[bar * 4 : bar * 4 + 4]
        if len(set(row)) == 1:
            options.append((bar, *parse_chord(row[0]), max(0.0, typical - levels[bar] - 3)))
    if not options:
        raise SystemExit(f"{song.name}: no bar holds a single chord there, so it cannot follow. Give the loop other bars.")
    table, back = None, []
    shifts = []
    for chord, _ in chords:
        root, minor = parse_chord(chord)
        row, moves = [], []
        for bar, r, m, quiet in options:
            move = min(((root - r) % 12 + 12 * k for k in (-1, 0)), key=lambda s: abs(s - around))
            moves.append(move)
            row.append(abs(move - around) * 0.8 + 0.15 * quiet + (4 if m != minor else 0) + max(0, abs(move) - 5) * 2)
        row = np.array(row)
        if table is None:
            table = row
        else:
            here = np.array([o[0] for o in options])
            now, earlier = np.array(moves), np.array(shifts[-1])
            jump = np.full((len(options), len(options)), 1.4)    # from an option (row) to an option (column)
            jump[here[:, None] == here[None, :]] = 1.8
            jump[(here[None, :] == here[:, None] + 1) & (now[None, :] == earlier[:, None])] = 0
            total = table[:, None] + jump
            back.append(total.argmin(0))
            table = total.min(0) + row
        shifts.append(moves)
    path = [int(table.argmin())]
    for row in back[::-1]:
        path.append(int(row[path[-1]]))
    path = path[::-1]
    return [(options[j][0], shifts[i][j]) for i, j in enumerate(path)]


def loop(canvas, songs, layer):
    scene, song = canvas.scene, songs[layer["song"]]
    at, span = layer["at"], layer["for"]
    beats, chords = beats_and_chords(scene, layer)
    start = beats[0]
    wash = layer.get("wash")
    for stem in layer["stems"]:
        out = silence(SEAM + beats[-1] - start + 0.6)
        if layer.get("follow"):
            pieces, k = [], 0
            while k < len(chords):                               # one piece per chord, never across a bar line
                n = 1
                while k + n < len(chords) and chords[k + n] == chords[k] and (k + n) % 4:
                    n += 1
                pieces.append((chords[k], k, n))
                k += n
            found = matching_bars(song, [(c, n) for c, _, n in pieces], float(layer.get("shift", 0)), layer.get("bars"))
            typical = np.percentile(song.chart["levels"][stem], 70) + np.percentile(song.ride, 50)
            made = {}                                            # songs repeat themselves, so most pieces are needed more than once
            for i, ((_, k, n), (bar, shift)) in enumerate(zip(pieces, found)):
                target, tail = beats[k : k + n + 1], 0.3 if i == len(pieces) - 1 else 0.05
                key = (bar, n, shift, tail, *np.round(np.diff(target), 3))
                if key not in made:
                    made[key] = fit(song, stem, bar, n, target, shift, tail)
                x = made[key]
                put(out, x, beats[k] - start, np.clip(0.7 * (typical - level(x)), -8, 8))
        else:
            pace, takes = layer["pace"], layer["bars"]           # with pace 1.5, three of its beats pass in two of ours
            place = np.arange(len(beats))
            total, done, turn = span * 4 * pace, 0.0, 0
            while done < total - 1e-6:
                first, count = takes[turn % len(takes)]
                n = min(count * 4, int(np.ceil(total - done - 1e-6)))
                target = np.interp((done + np.arange(n + 1)) / pace, place, beats)
                over = max(0.0, (done + n - total) / pace)       # a last beat that would stick out past the end
                if over:
                    target[-1] += over * (beats[-1] - beats[-2])
                last = done + n >= total - 1e-6
                x = fit(song, stem, first, n, target, float(layer.get("shift", 0)), 0.3 if last and stem != "drums" else 0)
                put(out, x, target[0] - start)
                done, turn = done + n, turn + 1
            if stem == "drums":
                out = out[: int((SEAM + beats[-1] - start) * SR)]
        for kind in ("highpass", "lowpass"):
            if kind in layer:
                out = moving_filter(out, kind, layer[kind], scene, at)
        out = shape(out, layer, scene, at, 0.004, 0.02)
        if stem == "drums":
            low, high = split_low(out)
            canvas.put("low", low, start - SEAM)
            canvas.put("drums", high, start - SEAM)
            canvas.put("wide", hall(pad_end(high, 3), 500, 0.6), start - SEAM, -17 if wash is None else wash)
        elif stem == "bass":
            canvas.put("low", out, start - SEAM)
        else:
            canvas.put("vox" if stem == "vocals" else "music", out, start - SEAM)
            canvas.put("wide", hall(pad_end(out, 5), 250), start - SEAM, (-8 if stem == "vocals" else -7) if wash is None else wash)


# ---- new music


def pad(canvas, songs, layer):
    beats, chords = beats_and_chords(canvas.scene, layer)
    x = synths.pad(chords, beats, layer.get("center", 62), layer.get("bright", False), int(layer["at"]))
    x = synths.sweep(x, *_open(layer, 900, 2000), 0.15)
    x = synths.pump(x, beats - beats[0], float(layer.get("pump", 0.4)))
    x = x[: int((beats[-1] - beats[0] + 0.45) * SR)]
    canvas.with_room("syn", shape(normal(x), layer, canvas.scene, layer["at"], 1.2, 0.45), beats[0])


def arp(canvas, songs, layer):
    beats, chords = beats_and_chords(canvas.scene, layer)
    x = synths.sweep(synths.arp(chords, beats, int(layer.get("per_beat", 4)), int(layer.get("low", 60))), *_open(layer, 1200, 2800), 0.2)
    x = x[: int((beats[-1] - beats[0] + 0.3) * SR)]
    x = shape(normal(x), layer, canvas.scene, layer["at"], 1.0, 0.3)
    canvas.with_room("syn", x, beats[0], -5, 400, 3)
    canvas.put("wide", echo(pad_end(x, 3), (beats[1] - beats[0]) * float(layer.get("echo", 0.75)), 0.4), beats[0], -14)


def tune(canvas, songs, layer):
    scene, at = canvas.scene, layer["at"]
    start = scene.at(at)
    x = synths.lead(layer["notes"] * layer["times"], lambda beat: scene.at(at + beat / 4) - start)
    x = synths.sweep(x, *_open(layer, 1500, 2800), 0.25, 16)
    x = shape(normal(x), layer, scene, at, 0.03, 0.3)
    side = float(layer.get("pan", 0))
    x = x * np.array([(1 - side) ** 0.5, (1 + side) ** 0.5], "float32")
    beat = scene.at(at + 0.25) - start
    canvas.put("lead", x, start)
    canvas.put("wide", echo(pad_end(x, 5), beat * 1.5, 0.42), start, -10)
    canvas.put("wide", hall(pad_end(x, 5)), start, -4)


def _open(layer, first, last):
    value = layer.get("open", [first, last])
    return (float(value), float(value)) if isinstance(value, (int, float)) else (float(value[0]), float(value[1]))


# ---- the singer's own voice, as scenery


def choir(canvas, songs, layer):
    scene, song = canvas.scene, songs[layer["song"]]
    first, count = layer["from"]
    start, stop = scene.at(layer["at"]), scene.at(layer["at"] + layer["for"])
    x = cut(song, layer["stem"], song.time(first), song.time(first + count))
    x = synths.smear(repitch(x, float(layer.get("shift", 0))), (stop - start + 3) / (len(x) / SR), seed=int(first * 7) % 97)[: int((stop - start + 3) * SR)]
    x = shape(normal(fx(x, HighpassFilter(220), LowpassFilter(8000))), layer, scene, layer["at"], 3.0, 4.0)
    drift = np.sin(2 * np.pi * np.arange(len(x)) / SR / 17) * 0.4
    x = np.stack([x[:, 0] * (1 - drift), x[:, 1] * (1 + drift)], 1).astype("float32")
    canvas.with_room("wide", x, start - 1, -5)


def _own_voice(canvas, songs, layer):
    """The stretch of singing that sounds under this layer, in the same words and at the same moment."""
    song, a, b = canvas.scene.source
    if song.name != layer["song"]:
        raise SystemExit(f"{canvas.scene.name}: {layer['kind']} only works with the song that is playing")
    start, stop = canvas.scene.at(layer["at"]), canvas.scene.at(layer["at"] + layer["for"])
    speed = float(canvas.scene.spec.get("speed", 1))
    return song, a + start * speed, a + stop * speed, start


def halo(canvas, songs, layer):
    song, a, b, start = _own_voice(canvas, songs, layer)
    voice = cut(song, "vocals", a, b)
    for shift in layer.get("shifts", [12, -12]):
        x = shape(repitch(voice, shift), layer, canvas.scene, layer["at"], 0.05, 0.6)
        canvas.put("wide", hall(pad_end(x, 5), 200), start)


def echoes(canvas, songs, layer):
    song, a, b, start = _own_voice(canvas, songs, layer)
    beat = canvas.scene.beats[1] - canvas.scene.beats[0]
    spoken = [p for p in song.chart["phrases"] if a <= p[1] <= b]
    for (first, last), after in zip(spoken, spoken[1:] + [(b + 9, b + 9)]):
        if after[0] - last < 0.6:
            continue
        begin = max(first, last - 0.7)
        x = fade(cut(song, "vocals", begin, last + 0.05), 0.05, 0.1)
        canvas.put("wide", echo(pad_end(x, 6), beat * 1.5, 0.48), start + begin - a, layer["level"][0][1])


def riser(canvas, songs, layer):
    start, stop = canvas.scene.at(layer["at"]), canvas.scene.at(layer["at"] + layer["for"])
    canvas.put("fx", synths.riser(stop - start, 5 + int(layer["at"])), start, layer["level"][0][1])


def phrase(canvas, songs, layer):
    """A small moment of a song, exactly as it was recorded, laid down wherever it should be heard again."""
    scene, song = canvas.scene, songs[layer["song"]]
    first, count = layer["from"]
    x = sum(cut(song, stem, song.time(first), song.time(first + count)) for stem in layer["stems"])
    for kind, make in (("highpass", HighpassFilter), ("lowpass", LowpassFilter)):
        if kind in layer:
            x = fx(x, make(float(layer[kind])), make(float(layer[kind])))
    seconds, side = len(x) / SR, float(layer.get("pan", 0))
    x = fade(x, float(layer.get("fade_in", 0.02)), float(layer.get("fade_out", min(0.8, seconds / 3))))
    x = x * np.array([min(1, 1 - side), min(1, 1 + side)], "float32")
    for k, bar in enumerate(layer["lands"]):                        # `lead` is how much of it comes before the bar it lands on
        lands = scene.at(layer["at"] + bar)
        beat = scene.at(layer["at"] + bar + 0.25) - lands
        source = (song.time(first + count) - song.time(first)) / count / 4
        ratio = source / beat                                    # follow the tempo only where the two really belong together
        near = min((0.5, 2 / 3, 1, 1.5, 2), key=lambda r: abs(np.log(ratio * r)))
        speed = float(ratio * near) if abs(np.log(ratio * near)) < 0.06 else 1.0
        y = bend(x, [0, seconds], [0, seconds / speed], float(layer.get("shift", 0)))
        start = lands - (song.time(first + layer["lead"]) - song.time(first)) / speed
        gain = float(np.interp(layer["at"] + bar, *zip(*[(layer["at"] + b, v) for b, v in layer["level"]])))
        if not layer.get("ghost"):                               # a ghost is only the room and the echo of the moment
            canvas.put("music", y, start, gain)
        canvas.put("wide", hall(pad_end(y, 6), 250), start, gain + float(layer.get("wash", -5)))
        if layer.get("echo"):
            canvas.put("wide", echo(pad_end(y, 7), beat * float(layer["echo"]), 0.5), start, gain - 9)


def swell(canvas, songs, layer):
    """The room of a coming moment, played backwards, so the music seems to breathe in before it."""
    scene, song = canvas.scene, songs[layer["song"]]
    first, count = layer["from"]
    start, stop = scene.at(layer["at"]), scene.at(layer["at"] + layer["for"])
    x = sum(cut(song, stem, song.time(first), song.time(first + count)) for stem in layer["stems"])
    x = repitch(fade(x, 0.01, 0.1), float(layer.get("shift", 0)))
    room = hall(pad_end(x, stop - start + 1), 200, 0.97)[::-1]
    n = int((stop - start) * SR)
    tail = room[-n - int(0.02 * SR) :][:n]
    tail = tail * (np.linspace(0, 1, len(tail)) ** 1.6)[:, None].astype("float32")
    canvas.put("wide", fade(normal(tail), 0.05, 0.03) * db(-21), start, layer["level"][0][1])


def boom(canvas, songs, layer):
    canvas.put("fx", synths.boom(), canvas.scene.at(layer["at"]), layer["level"][0][1])


DRAW = {f.__name__: f for f in (loop, phrase, swell, pad, arp, tune, choir, halo, echoes, riser, boom)}


def _render_scene(path, work, index, folder):
    warnings.filterwarnings("ignore")
    story = load(path, work)
    scene = story.scenes[index]
    canvas = Canvas(scene)
    if scene.kind == "play":
        play(canvas, story.songs)
    for layer in scene.layers:
        DRAW[layer["kind"]](canvas, story.songs, layer)
    for name, x in canvas.bus.items():
        np.save(os.path.join(folder, f"scene{index}_{name}.npy"), x)
    return index


def render(story, jobs=None, say=print):
    """Render every scene (several at once), then lay them over each other."""
    folder = os.path.join(story.work, "_mix")
    os.makedirs(folder, exist_ok=True)
    order = sorted(range(len(story.scenes)), key=lambda i: -story.scenes[i].length)
    jobs = min(jobs or max(1, min(4, (os.cpu_count() or 2) // 3)), len(order))
    if jobs == 1:
        for i in order:
            _render_scene(story.path, story.work, i, folder)
            say(f"  {story.scenes[i].name}")
    else:
        with ProcessPoolExecutor(jobs, mp_context=multiprocessing.get_context("spawn")) as pool:
            for i in pool.map(_render_scene, *zip(*[(story.path, story.work, i, folder) for i in order])):
                say(f"  {story.scenes[i].name}")
    total = {}
    for name in BUSES:
        x = silence(story.length)
        for i, scene in enumerate(story.scenes):
            part = os.path.join(folder, f"scene{i}_{name}.npy")
            put(x, np.load(part), scene.start - LEAD_IN)
            os.remove(part)
        total[name] = x
    total["lead"] = duck(total["lead"], total["vox"], 6)
    total["syn"] = duck(total["syn"], total["vox"], 3)
    total["wide"] = duck(total["wide"], total["vox"], 1.5)
    for name, x in total.items():
        write(os.path.join(folder, f"{name}.wav"), fade(x, 0.001, min(5.0, story.length / 6)))
    with open(os.path.join(folder, "marks.json"), "w") as f:
        json.dump(dict(marks=story.marks, length=story.length), f)
    return folder
