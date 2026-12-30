# The story file

A story is a YAML file with songs and scenes. Bars count from 0 and match the map that `heaven listen` prints. Inside a scene, bars count from the start of that scene.

```yaml
title: First Light
songs:
  first: {}
  second:
    fix_chords: {12: "Dm Dm Dm Dm"}   # from bar 12, one chord per bar (Dm/G splits a bar)
scenes:
  - play: first
    bars: [start, 96]
    layers:
      - pad: {at: 16, level: [[0, -34], [48, -27]], open: [500, 2000]}
  - cross: [first, second]
    bars: 32
    tempo: [134, 119]
    chords:
      - "Gm Gm Eb Dm Gm Gm Eb Dm"
      - "Gm Gm Eb Dm Gm Gm Eb/F F"
      - {song: second, bars: [8, 4], times: 4}
    layers:
      - loop: {song: first, stems: [drums, bass], bars: [15, 4], for: 16}
  - play: second
    bars: [0, end]
    fade_out: 3
tail: 8
```

At the top level, `title` names the files, `tail` is how many seconds the last room rings, and `air` (default 3) is how much sparkle the master adds above 16 kHz, which low quality files are missing.

## Two ideas used everywhere

**Levels.** `0` means as loud as in the song. `off` is silence. A list draws a line over the bars: `[[0, -30], [16, -22]]`. For `pad`, `arp`, `tune` and `choir` the number is a plain level, where -23 is up front, -28 is present and -34 is a hint.

**Placing a layer.** `at` is the bar where it starts (default 0). `for` is how many bars it lasts (default: to the end of the scene). `fade_in` and `fade_out` are in seconds.

## play

Plays a song as it is.

| setting | meaning |
|---|---|
| `play` | name of the song |
| `bars` | `[from, to]`. `start` and `end` mean the very edges of the file |
| `voice` `drums` `bass` `music` | level of that part, a number or a line |
| `air` | reverb per part: `{voice: -11, music: -15, drums: -17}` |
| `fade_in` `fade_out` | seconds |
| `ring` | seconds the last notes keep ringing after the scene ends |
| `pickup` | seconds of singing to bring in before the first bar, when the first word starts early |
| `shift` `speed` | change the key in semitones, or the speed (1.02 is 2 percent faster) |
| `name` | what to call the scene in the timeline |
| `crossing` | `true` when this stretch of the song is the bridge between two songs. The crossing checks then look at it |

## cross

An open floor. Only what you put in `layers` plays.

| setting | meaning |
|---|---|
| `cross` | names of the two songs, just for reading |
| `bars` | length |
| `tempo` | `[from, to]` in bpm |
| `chords` | rows of one chord per bar, `Am/G` for two in a bar, or `{song, bars: [from, count], times, shift}` |

## Layers

| layer | what it does | settings besides `at`, `for`, `level` |
|---|---|---|
| `loop` | plays bars of a song, straight through or round and round | `song`, `stems` (any of `drums` `bass` `other` `vocals`), `bars: [first, count]` or several takes in turn `[[16, 4], [40, 8]]`, `shift`, `follow`, `pace`, `highpass`, `lowpass`, `wash` (reverb) |
| `phrase` | a small moment of a song, exactly as recorded, wherever you want it again | `song`, `stems`, `from: [bar, bars]`, `lands: [bars]`, `lead` (how many bars of it come before the landing), `shift`, `highpass`, `lowpass`, `wash`, `echo` (beats), `pan`, `ghost` (only its room and echo, not the moment itself) |
| `swell` | a coming moment played backwards as reverb, like a breath in | `song`, `stems`, `from: [bar, bars]`, `shift` |
| `pad` | long warm chords | `open: [from, to]`, `pump`, `bright`, `center` (middle note, 62 is D4) |
| `arp` | running plucked notes | `open`, `per_beat`, `low` (lowest note), `echo` (beats) |
| `tune` | a singing lead | `notes: "E5:2 G5:1 r:1"` (note, octave, beats), `times`, `open`, `pan` (-1 to 1) |
| `choir` | a held note of the singer, stretched into a cloud. `stem: other` does it with a chord of the band | `song`, `from: [bar, bars]`, `stem`, `shift` |
| `halo` | the singing an octave up and down, as reverb | `song` (the one playing), `shifts` |
| `echoes` | the ends of lines drift away | `song` (the one playing) |
| `riser` | rushing air into the next moment | |
| `boom` | one deep soft hit | |

`follow: true` makes a loop play the scene's chords. The engine looks for bars of that song with the same chord, or moves the nearest one. `bars` then limits where it may look, and `shift` says which move to prefer.

`pace` is how many of the song's beats pass in one beat of the scene: `2` for double time, `1.5` for a straight song inside a rolling one. See `crossing.md`.

`highpass` and `lowpass` take a frequency or a line: `[[0, 900], [8, 60]]`.

## Song settings

`fix_chords: {bar: "chords"}` corrects the chart. The synths and the following loops use the corrected chords.

## Commands

```
heaven doctor                         is everything installed
heaven listen song.mp3 --name first   split it and map it (--bpm, --bar-at to correct, any tempo)
heaven map first --every 1            the map again, bar by bar
heaven hum first 40 4                 strongest melody notes in bars 40 to 44
heaven plan first second              write a first story (--full, --weave third, --bars 24)
heaven make story.yaml                render, master and check (--outline, --version loud)
heaven check story.yaml               measure the last render again
heaven demo                           try everything on two songs it writes itself
```
