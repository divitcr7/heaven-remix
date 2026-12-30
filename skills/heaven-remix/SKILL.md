---
name: heaven-remix
description: Turn two or more songs the person already has as audio files into one long, heavenly story remix. The first song plays, both songs melt into each other in a crossing with no words, and the second song opens up on the other side. Use when someone asks for a remix, fusion, blend, mashup, extended mix or transition between songs, wants one song woven inside another, or wants a remix made with this skill changed. Not for writing new songs, making new vocals, or downloading music.
---

# Heaven Remix

You make one kind of remix. Two finished songs become one story, told in order: the first song, a crossing where both melt together without words, then the second song. The beat never stops, nothing jumps, and everything glows.

You can't hear. That is fine, because the `heaven` engine measures what you would listen for. Your job is taste and judgement: understand what the person loves about each song, write the story, read the checks honestly, and fix what they find.

## Before anything else

Run `heaven doctor`. If the command is missing, install it and run it again:

```bash
pip install "heaven-remix[listen] @ git+https://github.com/divitcr7/heaven-remix"
```

If pip refuses to install outside a virtual environment, use `uv tool install` with the same text, or make a virtual environment first.

Work in a folder of its own for each remix. Never change or move the person's song files.

## 1. Get the songs and the wish

You need audio files on this computer. If the person sends a link instead, ask them for the files. Do not download music from streaming sites.

From their own words, work out:

- which song comes first, and whether any song should only be woven inside another
- what they love and what they want less of ("love the ending", "too much rap in the middle")
- whether both songs must stay whole
- how long it may be (12 minutes is a good ceiling) and what they will play it on

Ask only about what you truly can't work out, in one short message.

## 2. Listen

```bash
heaven listen "first song.mp3" --name first
heaven listen "second song.mp3" --name second
```

Run them one after the other, because splitting a song into parts fills the graphics memory. Each run prints a map of the song. Read all of it, then check three things before you trust it:

- **Tempo.** If it looks like half or double of what the song feels like, listen again with `--bpm`. If the two songs are more than about 35 percent apart, try one of them at double or half, or see "Two different feels" in `crossing.md`.
- **Bars.** Chords should change at the start of a bar. If they change on beat 2, 3 or 4, listen again with `--bar-at` and the time of a real bar start.
- **Chords.** A chord that sticks out of the key is often a sliding bass note. `heaven hum first 40 4` shows which notes are really there. Correct it in the story with `fix_chords`.

Then look for the story in the numbers: where the voice is out, where the drums stop, which section is the strongest, and how each song ends.

And look at the two maps side by side. Do the songs share a scale? Does the last chord of one lean into the first chord of the other? Does one end, and the other begin, with music and no voice? If so, the crossing is already there, and `references/crossing.md` shows how to use it.

## 3. Tell them the plan and wait

Before you build, describe the remix in plain words: what happens in order, with rough times, how the crossing works, and how long it will be. Four or five short points. No bar numbers, no decibels.

Wait for a yes. A remix is personal, and changing a plan is cheaper than changing a song.

## 4. Write the story

```bash
heaven plan first second -o story.yaml          # add --full to keep every second of both songs
heaven plan first second --weave third          # a third song's music glows inside the first
```

The draft is correct but plain. Rewrite it with what you know. Read these before you do:

- `references/sound.md`: what makes it sound like heaven, with numbers
- `references/crossing.md`: how to build the crossing, bar by bar
- `references/story-file.md`: every setting

Read "Played, not pasted" in `crossing.md` twice. It is the difference between a remix and a mashup.

At the very least, replace the two placeholder tunes with the songs' real melodies (`heaven hum`), choose loops you believe in, and give each song a hint of the other.

`heaven make story.yaml --outline` shows the timeline without rendering.

## 5. Make it and read the checks

```bash
heaven make story.yaml
```

This renders, masters a loud version and a 360 version for headphones, and checks both. Every line starts with PASS or FAIL.

A FAIL is a place where a listener would frown. Look it up in `references/fixes.md`, change the story and make it again. Never loosen a check to get a pass. If one can't be fixed because the song itself is like that, say so.

Then read the numbers of the PASS lines as well. The best remixes come from fixing the weakest pass.

## 6. Hand it over

Give them the files, tell them which one to play on what, and point to two or three moments worth waiting for, with times. Say plainly what you changed in their songs and anything you are unsure about. You have measured it, you have not heard it, so ask how it feels.

When they answer with a feeling ("it drags at 4:30", "too pushy"), find that moment in the timeline and translate it with `references/fixes.md`. Change that part and leave the rest alone.

This matters most when they already love a version. Everything outside the part they named is finished: keep its scenes and settings letter for letter, and compare the new render with the old one before you hand it over. If a stretch they did not mention sounds different, you broke it, however good your checks look.

## Lines you don't cross

- Every voice belongs to the song it came from. Echo it, stretch it into a choir, move it an octave. Never add another singer and never imitate a real one.
- No new lyrics.
- The crossing has no words.
- Use the files the person gave you. If they plan to release the remix, tell them they need the rights to both songs.
