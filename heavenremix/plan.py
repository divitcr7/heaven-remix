"""Write a first draft of a story from what `listen` found. It is a starting point to rewrite, not a verdict."""

import numpy as np

from .listen import clock
from .synths import NOTES, parse_chord


def strong_bars(chart):
    """First and last bar where the song is at full strength: loud, with its drums in."""
    whole, drums = np.array(chart["whole"]), np.array(chart["levels"]["drums"])
    ok = (whole > np.percentile(whole, 65) - 4) & (drums > np.percentile(drums, 65) - 7)
    spots = np.flatnonzero(ok)
    return (int(spots[0]), int(spots[-1])) if len(spots) else (0, len(whole) - 1)


def bar_chords(chart, first, count):
    out = []
    for b in range(first, first + count):
        row = chart["chords"][b * 4 : b * 4 + 4]
        parts = [row[0]] if len(set(row)) == 1 else ([row[0], row[2]] if row[0] == row[1] and row[2] == row[3] else row)
        out.append("/".join(parts))
    return out


def sketch_tune(chords, high=74):
    """A plain singing line through the chords: long notes that move by the smallest steps."""
    notes, last = [], high
    for i, bar in enumerate(chords):
        root, minor = parse_chord(bar.split("/")[0])
        tones = [root, root + (3 if minor else 4), root + 7]
        near = sorted((m for m in range(67, 86) if m % 12 in [t % 12 for t in tones]), key=lambda m: abs(m - last))
        first = near[1] if near[0] == last and i % 2 else near[0]
        second = min((m for m in near if m != first), key=lambda m: abs(m - first - (2 if i % 4 < 2 else -2)))
        notes += [(first, 3 if i % 2 == 0 else 2), (second, 1 if i % 2 == 0 else 2)]
        last = second
    return " ".join(f"{NOTES[m % 12]}{m // 12 - 1}:{n}" for m, n in notes)


def clean_loop(chart, what, size=4):
    found = chart["loops"][what]
    if not found:
        return [strong_bars(chart)[0], size]
    first, count = found[0]
    return [first, count]


def bpm_at(chart, bar):
    row = np.array(chart["bars"][min(bar, len(chart["bars"]) - 1)])
    return float(180 / (row[3] - row[0]))


def draft(a, b, weave=None, full=False, bars=32, title=None):
    """Story text for: all of a, a crossing, all of b. `weave` is a third song whose music glows inside a."""
    A, B = a["name"], b["name"]
    a_first, a_last = strong_bars(a)
    b_first, _ = strong_bars(b)
    leave = len(a["bars"]) if full else a_last + 1
    enter = 0 if full else b_first
    before, after = bpm_at(a, a_last), bpm_at(b, b_first)
    warnings = []
    if not 0.72 < after / before < 1.4:
        better = min((after / 2, after * 2), key=lambda q: abs(np.log(q / before)))
        warnings.append(f"# {A} runs at {before:.0f} and {B} at {after:.0f} bpm. That is too far to bend. Listen to {B} again with --bpm {better:.0f}.")
    a_beat, a_music = clean_loop(a, "beat"), clean_loop(a, "music")
    b_beat, b_music = clean_loop(b, "beat"), clean_loop(b, "music")
    half = bars // 2
    a_home, b_home = bar_chords(a, a_beat[0], a_beat[1]), bar_chords(b, b_beat[0], b_beat[1])
    first_half = (a_home * half)[:half]
    second_half = (b_home * half)[: bars - half]
    glow = weave["name"] if weave else B
    quiet_end = len(a["bars"]) - 1 - a_last
    q = lambda n: int(round(n / 4) * 4)
    n_a, n_b = leave, len(b["bars"]) - enter
    lines = [
        f"title: {title or f'{A} to {B}'}",
        *warnings,
        "songs:",
        *(f"  {c['name']}: {{}}   # {c['bpm']:.0f} bpm, {c['key']}, {clock(c['seconds'])}" for c in ([a, b] + ([weave] if weave else []))),
        "",
        "scenes:",
        f"  # {A}, as it is, with a little more sky above it",
        f"  - play: {A}",
        f"    bars: [start, {'end' if full else leave}]",
        "    layers:",
        f"      - pad: {{at: {a_first}, level: [[0, -34], [{q(n_a * 0.6)}, -27]], open: [500, 2200]}}",
        f"      - arp: {{at: {q(n_a * 0.35)}, level: [[0, -36], [{q(n_a * 0.4)}, -29]], open: [700, 3200], per_beat: 2}}",
        f"      - loop: {{song: {glow}, follow: true, at: {a_first}, level: [[0, -16], [{q(n_a * 0.6)}, -9]], highpass: 200}}   # {glow}'s own sound, playing {A}'s chords",
        f"      - halo: {{song: {A}, at: {q(n_a * 0.65)}, level: -14}}",
        f"      - echoes: {{song: {A}, level: -14}}",
    ]
    if full and quiet_end >= 4:
        lines += [
            f"      # {A} ends without its beat. Keep the beat going, or the energy dies right before the crossing.",
            f"      - loop: {{song: {A}, stems: [drums], bars: {a_beat}, at: {a_last + 1}, level: [[0, -3], [4, -1]]}}",
        ]
    lines += [
        "",
        "  # The crossing. No words. One beat hands over to the other, and both tunes sing.",
        f"  - cross: [{A}, {B}]",
        f"    bars: {bars}",
        f"    tempo: [{before:.2f}, {after:.2f}]",
        "    chords:",
        f"      - \"{' '.join(first_half)}\"",
        f"      - \"{' '.join(second_half)}\"",
        "    layers:",
        f"      - loop: {{song: {A}, stems: [drums], bars: {a_beat}, level: [[0, 0], [{half}, -2], [{bars - 4}, -10], [{bars - 1}, -16]]}}",
        f"      - loop: {{song: {B}, stems: [drums], bars: {b_beat}, at: {bars // 4}, level: [[0, -14], [{bars // 4}, -5], [{half}, -1]], highpass: [[0, 900], [{bars // 4}, 60]]}}",
        f"      - loop: {{song: {A}, stems: [bass], bars: {a_beat}, for: {half}}}",
        f"      - loop: {{song: {B}, stems: [bass], bars: {b_beat}, at: {half}}}",
        f"      - loop: {{song: {A}, stems: [other], follow: true, level: [[0, 1], [{half}, -1], [{bars - 1}, -7]]}}",
        f"      - loop: {{song: {B}, stems: [other], follow: true, level: [[0, -14], [{half}, -2], [{bars - 1}, 1]]}}",
        f"      - pad: {{level: [[0, -27], [{half}, -23], [{bars - 1}, -22]], open: [1200, 6500], bright: true}}",
        f"      - arp: {{at: 4, level: [[0, -30], [{half - 4}, -26]], open: [1400, 8000]}}",
        "      # Swap these two for the songs' real tunes. `heaven hum` shows you their notes.",
        f"      - tune: {{at: 4, notes: \"{sketch_tune(first_half[4:half])}\", level: -24, open: [1300, 2800]}}",
        f"      - tune: {{at: {half}, notes: \"{sketch_tune(second_half[: bars - half - 1], 79)}\", level: -22, open: [2200, 4200]}}",
        f"      - boom: {{at: {half}, level: -11}}",
        f"      - riser: {{at: {bars - 4}, level: -8}}",
        "",
        f"  # {B}, wide open",
        f"  - play: {B}",
        f"    bars: [{'start' if full else enter}, end]",
        "    fade_out: 3",
        "    layers:",
        "      - boom: {at: 0, level: -9}",
        f"      - pad: {{level: [[0, -26], [{q(n_b * 0.7)}, -26]], open: [1100, 2600]}}",
        f"      - loop: {{song: {A}, follow: true, level: -10, highpass: 200}}   # {A} is still here, underneath",
        f"      - halo: {{song: {B}, at: {q(n_b * 0.3)}, level: -14}}",
        f"      - echoes: {{song: {B}, level: -14}}",
    ]
    if full and enter < b_first:
        lines.append(f"      - loop: {{song: {B}, stems: [drums], bars: {b_beat}, for: {b_first}, level: -3}}   # the beat never stops")
    lines += ["", "tail: 8   # seconds of room after the last note", ""]
    return "\n".join(lines)
