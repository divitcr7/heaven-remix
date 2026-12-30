<p align="center">
  <img src="docs/images/hero.svg" alt="Heaven Remix. Two songs go in. One long sunrise comes out." width="100%">
</p>

Every great night of music has that one minute where you stop knowing which song you are in. The old one hasn't left yet. The new one is already here. Nobody is singing, and somehow it's the best part of the night.

This repo makes that minute, and then builds a whole song around it.

Give it two tracks you love. The first one plays, and the room around it slowly gets bigger. Then the voices step back, two beats fall into step, two melodies meet in mid air, and by the time you notice, you're standing inside the second song. The beat never stopped.

It makes one kind of remix and no other. Think of it as a genre with a doorman.

<p align="center">
  <a href="#make-your-first-one"><b>Make your first one</b></a> &nbsp;·&nbsp;
  <a href="docs/prompting.md"><b>How to ask for it</b></a> &nbsp;·&nbsp;
  <a href="#inside-the-crossing"><b>Inside the crossing</b></a> &nbsp;·&nbsp;
  <a href="#what-it-believes"><b>What it believes</b></a>
</p>

## Make your first one

Heaven Remix is a skill for an AI agent, with a real audio engine underneath. You talk, the agent decides, the engine does the work on your own computer.

**In Claude Code**

```
/plugin marketplace add divitcr7/heaven-remix
/plugin install heaven-remix@heaven-remix
```

Open a folder with two songs in it and say what you want:

> Turn night.mp3 and morning.mp3 into one heavenly remix. Night goes first, and keep both songs whole.

It listens to both, tells you its plan in a few plain sentences, and waits for your yes. Then it goes quiet for a while and comes back with two finished versions: one loud, one that moves around your head on headphones.

**In another agent.** Copy the folder [`skills/heaven-remix`](skills/heaven-remix) to wherever it keeps its skills. It's plain Markdown.

**With your own hands.** No agent needed:

```bash
pip install "heaven-remix[listen] @ git+https://github.com/divitcr7/heaven-remix"

heaven doctor                      # is everything in place?
heaven listen night.mp3 --name night
heaven listen morning.mp3 --name morning
heaven plan night morning          # writes story.yaml, a first draft
heaven make story.yaml             # renders, masters, and checks its own work
```

If pip refuses, `uv tool install` takes the same line. No songs at hand? `heaven demo` writes two tiny ones from scratch and joins them, so you can see the whole thing run in about a minute. Treat it as a soundcheck. The magic needs songs somebody meant.

## How to ask for it

You don't need a word of music theory. Talk the way you would to a friend who happens to own a studio.

| Tell it | Because |
|---|---|
| which song comes first | a story has a direction |
| the part you'd never let anyone touch | it will build toward that part and leave it alone |
| the two seconds you always rewind for | it will find them, bring them back where there is room, and let them lead the way into the second song |
| the part you always skip | it can thin it out, soften it or play it without words |
| how you want to feel halfway through | "weightless" and "unstoppable" lead to two different crossings |
| what you'll play it on | a kitchen speaker and good headphones want different things |

And once you've heard it, answer with a feeling and a time. "It goes flat around 4:10" is a perfect note. So is "too pushy". The skill knows how to turn those into changes.

There are ready made prompts, and a phrasebook for giving notes, in **[the prompting guide](docs/prompting.md)**.

## Inside the crossing

<p align="center">
  <img src="docs/images/crossing.svg" alt="A map of a 32 bar crossing, showing which layers fade out, which fade in, and where the bass and key change" width="100%">
</p>

This is a real one, drawn from [the example story](examples/dusk-to-dawn.yaml) in this repo.

Nothing here happens all at once. The first song's beat carries on as if nobody had left. Eight bars in, the second song's hats appear, thin and far away. The bass and the key change hands at bar 16, while the beat stays exactly as it was, which is why you feel it and don't hear it. The first song's melody plays, the second one answers, and for the last eight bars they sing together, one on your left and one on your right.

Meanwhile the speed slides from one song's tempo to the other's, a hair with every beat. You'd need a stopwatch to catch it.

Not every pair needs all of that. Sometimes two songs turn out to share a scale, and the last chord of one leans straight into the first chord of the other. Then nothing is looped at all. The first song breathes out, the second breathes in, and the skill gets out of the way.

## What it believes

**The beat never stops.** You can take away the voice, the bass, the whole sky. Leave the pulse.

**Leave while it's still strong.** Songs like to wind down before they end. If the crossing starts after that, it starts from nothing. So the first song either hands over at its peak, or its own beat keeps rolling under the quiet goodbye.

**The singer is the singer.** Their voice may echo, bloom into a choir or float an octave up. Nobody else is added, nobody is imitated, and no one writes them new words.

**Played, not pasted.** The crossing isn't a loop with effects on it. It's long stretches of both recordings, running straight through, on chords the first song was going to play anyway.

**Every new note asks permission.** The synths have no presets and no favourite riffs. They read the chords of your songs and play those.

**Each song keeps a secret from the other.** Long before they meet, a trace of the second song is already hiding in the first. You won't notice until the second listen.

**Space beats loudness.** When something needs to feel bigger, it gets a bigger room.

## It can't hear, so it measures

A computer has no idea whether something is beautiful. It can tell you where it's broken, though, and most remixes that feel wrong are broken somewhere specific. So every finished remix has to answer the questions a picky listener would ask. This is part of what the example story gets back:

```
PASS  energy: highs on the way through crossing never sags (deepest -2.2 dB at 0:54.0, limit -7.5)
PASS  energy: the drums never fade for long through crossing
PASS  joins: no clicks (worst 0.91 at 0:59.7, limit 2.4)
PASS  natural: the tone never jumps around crossing (biggest 5.1 dB at 0:40.2, limit 6)
PASS  natural: crossing is made of the songs, not of synths (the songs are 6.8 dB louder)
PASS  voice: crossing is pure music (loudest voice -120 dB)
PASS  voice: words stay on top in dawn (new layers add 0.9 dB behind the singer, most at 2:05.0: 1.0 dB)
PASS  timing: crossing, bars 0 to 16, hits land -2 ms from the grid
PASS  harmony: tune in crossing, bar 0, agree with the music (0.61)
PASS  finish: Dusk to Dawn, by hand (Loud).wav is loud enough and not crushed (-10.5 LUFS)
```

The energy check has a story. One early remix passed everything, and a listener still said it went flat somewhere before the songs changed over. They were right. For a dozen seconds the highs had dropped by 12 dB and the drums had all but vanished, and the volume meter never noticed. That moment is a test now.

The natural check has one too. Another crossing passed every test we had and still felt assembled, like furniture: short loops, half a second of nothing before the second song, and synths doing the work the bands should have done. Now the bands simply play on without their singers. The best checks in here started as somebody's shrug.

## The story file

Behind every remix is a short text file you can read, change and run again. This is a whole one:

```yaml
title: Night into Morning
songs: {night: {}, morning: {}}
scenes:
  - play: night
    bars: [start, 88]
    layers:
      - pad: {at: 32, level: [[0, -34], [40, -27]], open: [500, 2200]}
      - echoes: {song: night}

  - cross: [night, morning]
    bars: 32
    tempo: [120, 128]
    chords:
      - "Am F C G  Am F C G  Am F C G  Am F C E"
      - {song: morning, bars: [16, 8], times: 2}
    layers:
      - loop: {song: night, stems: [drums], bars: [40, 4], level: [[0, 0], [31, -18]]}
      - loop: {song: morning, stems: [drums], bars: [16, 4], at: 8, level: [[0, -14], [12, 0]]}
      - pad: {level: -24, open: [1200, 6500]}
      - tune: {at: 4, notes: "E5:3 D5:1 C5:4 A5:3 G5:1 E5:4"}

  - play: morning
```

Everything counts in bars, so you can write it with the song playing and your foot tapping. [All the settings are here](skills/heaven-remix/references/story-file.md), and [the sound itself, with numbers, is here](skills/heaven-remix/references/sound.md).

## Good to know

- **Your music stays home.** Splitting, rendering and mastering all happen on your computer. The only download is the model that splits songs into parts, once.
- **What you need.** Python 3.10 or newer and a few gigabytes of free disk. It's built and tuned on a Mac with Apple silicon. The tests also run on Linux. Nobody has tried Windows yet, so you could be first.
- **How long it takes.** On an M5 Pro, splitting takes about a minute and a half per song, and a sixteen minute remix took under six minutes to render, master and check. Older machines will want a coffee. Machines without a graphics chip will want lunch.
- **What comes out.** 24-bit WAV and FLAC, plus a 320 kbps M4A (built in on a Mac, needs `ffmpeg` elsewhere).
- **Better files, better heaven.** It adds a little air to low quality MP3s, but it can't put back what was thrown away.
- **It isn't for everything.** Songs with no steady beat, songs that keep changing speed, and tempos more than about a third apart will fight you.

## Whose music is it?

There's no music in this repo, and the skill won't download any. Bring files you own. A remix for your own headphones and a remix on a streaming service are two very different things, and the second one needs a yes from the people who made both songs.

## Thanks

Splitting is done by [Demucs](https://github.com/adefossez/demucs). Filters, reverb and time stretching come from [Pedalboard](https://github.com/spotify/pedalboard), which carries Rubber Band inside. [librosa](https://github.com/librosa/librosa) does the listening and [pyloudnorm](https://github.com/csteinmetz1/pyloudnorm) keeps the volume honest.

The code here is [MIT](LICENSE). Pedalboard is GPLv3, which matters if you ever ship the two together as one product.

<p align="center"><i>Put on good headphones. Wait for the crossing.</i></p>
