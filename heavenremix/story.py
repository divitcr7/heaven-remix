"""Read a story file (YAML), check it, and lay it out in time.

A story is a list of scenes. A scene either plays a song untouched (`play`) or is an open floor where
loops from both songs and new synths meet (`cross`). Layers are placed in bars, never in seconds.
"""

import json
import os
from dataclasses import dataclass, field

import numpy as np
import yaml

from .synths import parse_chord, parse_tune, shift_chord

STEMS = ("vocals", "drums", "bass", "other")
LAYERS = {
    "loop": {"song", "stems", "bars", "shift", "follow", "highpass", "lowpass", "wash", "pace"},
    "phrase": {"song", "stems", "from", "lands", "shift", "highpass", "lowpass", "wash", "echo", "pan", "lead", "ghost"},
    "swell": {"song", "stems", "from", "shift"},
    "pad": {"open", "pump", "bright", "center"},
    "arp": {"open", "per_beat", "low", "echo"},
    "tune": {"notes", "times", "open", "pan"},
    "choir": {"song", "from", "shift", "stem"},
    "halo": {"song", "shifts"},
    "echoes": {"song"},
    "riser": set(),
    "boom": set(),
}
COMMON = {"at", "for", "level", "fade_in", "fade_out"}
PLAY = {"play", "name", "bars", "voice", "drums", "bass", "music", "air", "layers", "fade_in", "fade_out", "ring", "shift", "speed", "pickup", "crossing"}
CROSS = {"cross", "name", "bars", "tempo", "chords", "layers"}


class StoryError(ValueError):
    pass


@dataclass
class Song:
    name: str
    folder: str
    chart: dict

    def __post_init__(self):
        self.bars = np.array(self.chart["bars"])
        self.beats = self.bars.reshape(-1)
        self.chords = list(self.chart["chords"])
        self.ride = np.load(os.path.join(self.folder, "ride.npy"))

    def time(self, bar):
        """Seconds at a bar number (fractions welcome). Runs on past both ends at the nearest tempo."""
        k, last = float(bar) * 4, len(self.beats) - 1
        if k < 0:
            return float(self.beats[0] + k * (self.beats[4] - self.beats[0]) / 4)
        if k > last:
            return float(self.beats[-1] + (k - last) * (self.beats[-1] - self.beats[-5]) / 4)
        return float(np.interp(k, np.arange(last + 1), self.beats))

    def beat_times(self, first_bar, count):
        return np.array([self.time(first_bar + i / 4) for i in range(int(round(count * 4)) + 1)])

    def chords_at(self, first_bar, count):
        k = int(round(first_bar * 4))
        return [self.chords[min(max(i, 0), len(self.chords) - 1)] for i in range(k, k + int(round(count * 4)))]

    @property
    def seconds(self):
        return self.chart["seconds"]


@dataclass
class Scene:
    kind: str
    name: str
    start: float
    length: float
    beats: np.ndarray                                            # seconds from the start of the scene, one more than there are beats
    chords: list
    spec: dict
    layers: list
    source: tuple = None                                         # (song, from second, to second) for `play`

    @property
    def bars(self):
        return (len(self.beats) - 1) / 4

    def at(self, bar):
        """Seconds from the start of the scene at a bar number."""
        k, last = float(bar) * 4, len(self.beats) - 1
        if k > last:
            return float(self.beats[-1] + (k - last) * (self.beats[-1] - self.beats[-2]))
        return float(np.interp(k, np.arange(last + 1), self.beats))


@dataclass
class Story:
    title: str
    songs: dict
    scenes: list
    spec: dict
    path: str
    work: str
    marks: dict = field(default_factory=dict)

    @property
    def length(self):
        return self.scenes[-1].start + self.scenes[-1].length + float(self.spec.get("tail", 8))


def is_off(value):
    return value is False or value == "off"                      # note that 0 is not off: it means "as loud as in the song"


def points(value, bars, what="level"):
    """A number stays flat, `off` is silence, and [[bar, dB], ...] draws a line."""
    if is_off(value):
        return [[0.0, -120.0]]
    if value is None or value is True:
        return [[0.0, 0.0]]
    if isinstance(value, (int, float)):
        return [[0.0, float(value)]]
    try:
        out = [[float(b), -120.0 if is_off(v) else float(v)] for b, v in value]
    except (TypeError, ValueError) as error:
        raise StoryError(f"{what} should be a number, off, or a list like [[0, -30], [16, -22]], not {value!r}") from error
    if any(b <= a for (a, _), (b, _) in zip(out, out[1:])):
        raise StoryError(f"{what}: bar numbers have to go up, got {value!r}")
    return out


def beats_of(text):
    """'Am F/G' -> eight chord names, one per beat. A slash splits the bar."""
    row = []
    for bar in str(text).split():
        pieces = bar.split("/")
        if len(pieces) not in (1, 2, 4):
            raise StoryError(f"'{bar}' should be one chord, or two split by a slash (Am/G), for one bar")
        for piece in pieces:
            parse_chord(piece)
            row += [piece] * (4 // len(pieces))
    return row


def load_song(name, spec, work):
    folder = os.path.join(work, name)
    path = os.path.join(folder, "chart.json")
    if not os.path.exists(path):
        raise StoryError(f"'{name}' has not been listened to yet. Run: heaven listen <the file> --name {name}")
    with open(path) as f:
        song = Song(name, folder, json.load(f))
    for bar, chords in (spec or {}).get("fix_chords", {}).items():
        row, k = beats_of(chords), int(bar) * 4
        if k + len(row) > len(song.chords):
            raise StoryError(f"{name}: fix_chords at bar {bar} runs past the end of the song, which has {len(song.bars)} bars")
        song.chords[k : k + len(row)] = row
    return song


def _layer(raw, scene, songs, bars):
    if not isinstance(raw, dict) or len(raw) != 1:
        raise StoryError(f"{scene}: a layer is one name with its settings, like '- pad: {{level: -28}}', not {raw!r}")
    (kind, settings), = raw.items()
    where = f"{scene}, {kind}"
    if kind not in LAYERS:
        raise StoryError(f"{where}: no such layer. The layers are {', '.join(LAYERS)}.")
    s = dict(settings or {})
    unknown = set(s) - LAYERS[kind] - COMMON
    if unknown:
        raise StoryError(f"{where}: does not know {', '.join(sorted(unknown))}. It knows {', '.join(sorted(LAYERS[kind] | COMMON))}.")
    s["kind"], s["at"] = kind, float(s.get("at", 0))
    if s["at"] < -4 or s["at"] >= bars:
        raise StoryError(f"{where}: starts at bar {s['at']:g}, but the scene has {bars:g} bars")
    s["for"] = min(float(s.get("for", bars - s["at"])), bars - s["at"])
    if s["for"] <= 0:
        raise StoryError(f"{where}: 'for' has to be more than 0 bars")
    if "song" in LAYERS[kind]:
        if s.get("song") not in songs:
            raise StoryError(f"{where}: needs song: one of {', '.join(songs)}")
    if kind in ("loop", "phrase", "swell"):
        stems = s.get("stems", ["other"])
        s["stems"] = [stems] if isinstance(stems, str) else list(stems)
        if set(s["stems"]) - set(STEMS):
            raise StoryError(f"{where}: stems are {', '.join(STEMS)}")
    if kind == "choir" and s.setdefault("stem", "vocals") not in STEMS:
        raise StoryError(f"{where}: stem is one of {', '.join(STEMS)}")
    if kind in ("phrase", "swell", "choir"):
        first, count = s.get("from") or (None, None)
        if first is None or count <= 0 or first < 0 or first + count > len(songs[s["song"]].bars) + 1:
            raise StoryError(f"{where}: needs from: [first bar, how many bars], inside {s['song']}, which has {len(songs[s['song']].bars)}")
    if kind == "phrase":
        spots = s.get("lands", [0])
        s["lands"] = [float(b) for b in (spots if isinstance(spots, list) else [spots])]
        s["lead"] = float(s.get("lead", 0))
        if any(b < 0 or s["at"] + b >= bars for b in s["lands"]):
            raise StoryError(f"{where}: 'lands' lists bars counted from 'at', and they have to lie inside the scene")
    if kind == "loop":
        if "bars" not in s and not s.get("follow"):
            raise StoryError(f"{where}: needs bars: [first bar, how many]")
        if "bars" in s:
            if not isinstance(s["bars"][0], (list, tuple)):
                s["bars"] = [s["bars"]]                          # one take, or several that are played in turn
            total = len(songs[s["song"]].bars)
            for first, count in s["bars"]:
                if first < 0 or count < 1 or first + count > total:
                    raise StoryError(f"{where}: bars {first} to {first + count} are outside {s['song']}, which has {total}")
        s["pace"] = float(s.get("pace", 1))
        if not 0.25 <= s["pace"] <= 4 or (s.get("follow") and s["pace"] != 1):
            raise StoryError(f"{where}: pace is how many of the song's beats pass in one beat here, like 1.5 or 2, and it does not go together with follow")
    if kind == "tune":
        s["notes"] = parse_tune(s.get("notes", ""))
        if not s["notes"]:
            raise StoryError(f"{where}: needs notes, like 'E5:2 F#5:1 r:1'")
        s["times"] = int(s.get("times", 1))
        needed = sum(b for _, b in s["notes"]) * s["times"] / 4
        if needed > bars - s["at"] + 1e-6:
            raise StoryError(f"{where}: the tune lasts {needed:g} bars but only {bars - s['at']:g} are left in the scene")
        s["for"] = needed
    s["level"] = points(s.get("level", {"loop": 0, "phrase": 0, "swell": -6, "pad": -28, "arp": -31, "tune": -27, "choir": -29, "halo": -13, "echoes": -13, "riser": -9, "boom": -9}[kind]), bars, f"{where} level")
    return s


def _source_edge(song, value):
    if value == "start":
        return 0.0, 0.0
    if value == "end":
        return len(song.bars), song.seconds
    return float(value), song.time(value)


def _play(spec, song, songs, start):
    name = spec.get("name") or song.name
    unknown = set(spec) - PLAY
    if unknown:
        raise StoryError(f"{name}: does not know {', '.join(sorted(unknown))}. It knows {', '.join(sorted(PLAY))}.")
    first, last = spec.get("bars", ["start", "end"])
    (a, a_time), (b, b_time) = _source_edge(song, first), _source_edge(song, last)
    if b_time <= a_time:
        raise StoryError(f"{name}: bars {first} to {last} is not a stretch of music")
    speed = float(spec.get("speed", 1))
    beats = (song.beat_times(a, b - a) - a_time) / speed
    beats[-1] = (b_time - a_time) / speed
    beats[0] = 0.0
    shift = float(spec.get("shift", 0))
    chords = [shift_chord(c, round(shift)) for c in song.chords_at(a, b - a)]
    layers = [_layer(raw, name, songs, b - a) for raw in spec.get("layers") or []]
    return Scene("play", name, start, float(beats[-1]), beats, chords, spec, layers, (song, a_time, b_time))


def _cross(spec, songs, start):
    name = spec.get("name") or "crossing"
    unknown = set(spec) - CROSS
    if unknown:
        raise StoryError(f"{name}: does not know {', '.join(sorted(unknown))}. It knows {', '.join(sorted(CROSS))}.")
    try:
        bars, tempo = int(spec["bars"]), spec["tempo"]
    except KeyError as error:
        raise StoryError(f"{name}: a cross scene needs {error}") from error
    first, last = (tempo, tempo) if isinstance(tempo, (int, float)) else tempo
    if not (40 <= first <= 240 and 40 <= last <= 240):
        raise StoryError(f"{name}: tempo should be two speeds like [134, 119], not {tempo!r}")
    speeds = first + (last - first) * (np.arange(bars * 4) + 0.5) / (bars * 4)
    beats = np.concatenate([[0.0], np.cumsum(60 / speeds)])
    chords = []
    for part in spec.get("chords") or []:
        if isinstance(part, str):
            row = beats_of(part)
        else:
            song = songs.get(part.get("song"))
            if song is None:
                raise StoryError(f"{name}: chords need song: one of {', '.join(songs)}")
            at, count = part["bars"]
            row = [shift_chord(c, part.get("shift", 0)) for c in song.chords_at(at, count)]
        for chord in row:
            parse_chord(chord)
        chords += row * int(1 if isinstance(part, str) else part.get("times", 1))
    if not chords:
        raise StoryError(f"{name}: needs chords")
    if len(chords) < bars * 4:
        raise StoryError(f"{name}: has {bars} bars but only {len(chords) / 4:g} bars of chords")
    layers = [_layer(raw, name, songs, bars) for raw in spec.get("layers") or []]
    return Scene("cross", name, start, float(beats[-1]), beats, chords[: bars * 4], spec, layers)


def load(path, work=None):
    """Read a story file. Anything wrong in it is explained in plain words by a StoryError."""
    with open(path) as f:
        try:
            spec = yaml.safe_load(f)
        except yaml.YAMLError as error:
            raise StoryError(f"{path} is not valid YAML: {error}") from error
    if not isinstance(spec, dict) or not spec.get("songs") or not spec.get("scenes"):
        raise StoryError(f"{path} needs 'songs' and 'scenes'")
    work = work or os.path.join(os.path.dirname(os.path.abspath(path)), spec.get("work", "work"))
    names = spec["songs"] if isinstance(spec["songs"], dict) else {n: None for n in spec["songs"]}
    songs = {name: load_song(name, extra, work) for name, extra in names.items()}
    scenes, start = [], 0.0
    for i, raw in enumerate(spec["scenes"], 1):
        if "play" in raw:
            if raw["play"] not in songs:
                raise StoryError(f"scene {i}: plays '{raw['play']}', which is not in songs")
            scene = _play(raw, songs[raw["play"]], songs, start)
        elif "cross" in raw:
            scene = _cross(raw, songs, start)
        else:
            raise StoryError(f"scene {i}: starts with play or cross")
        scenes.append(scene)
        start += scene.length
    story = Story(spec.get("title", "Heaven Remix"), songs, scenes, spec, path, work)
    seen = {}
    for scene in scenes:
        seen[scene.name] = seen.get(scene.name, 0) + 1
        story.marks[scene.name if seen[scene.name] == 1 else f"{scene.name} {seen[scene.name]}"] = scene.start
    return story
