# The crossing

This is the minute people will remember. It is pure music: both beats, both tunes, no words.

## Length

24 to 32 bars, 45 to 60 seconds. Under 16 bars it is a DJ transition. Over 40 it is a third song.

## Played, not pasted

Some crossings sound assembled, like furniture. That happens when they are built from short loops. The notes can be right and the beat can be right, and it still sounds like a machine, because no band plays the same four bars five times in the same way.

**Let the songs play on.** Do not loop. Take a long row of bars that really follow each other in the song, 8 to 16 of them, and play them straight through without the voice: drums, bass and music from the same bars. It is the same band in the same room, so it cannot sound pasted.

```yaml
- loop: {song: first, stems: [drums], bars: [58, 12]}
- loop: {song: first, stems: [bass], bars: [58, 12], for: 12}
- loop: {song: first, stems: [other], bars: [58, 12], for: 12, level: 2}
```

**Find where the song already does it.** Most songs have a place where the singer stops and the band goes on, usually after the first chorus. Look at what comes right before that place. If the end of the song looks the same, jump from there into it, and nobody can hear the jump, because the song has made it once already.

**Walk there on the song's own chords.** Print both songs with `heaven map first --every 1` and look for a chord in the first song that leads into the second one.

| the first song can reach | and the second song starts on | what it feels like |
|---|---|---|
| the fifth of the new key (A, then Dm) | its home chord | coming home |
| the same fifth (A) | the chord above it (Bb) | the floor rises, very heavenly |
| any chord both songs own | that same chord | you never notice a change |

End the row of bars on that chord. Then the change of key is something the first song does, not something done to it.

**Send a melody across the border.** Keep the first song's `other` part running after the pivot, moved into the new key with `shift`, while the second song's bass and drums play under it. The tune stays and the ground changes. Two limits: every long note has to fit the new chords, and it has to be gone before the second singer starts. A borrowed melody under a rap or a bare verse does not sound like a bond between two songs. It sounds like a mistake.

**Fewer synths.** In the crossing the songs should be at least 5 dB louder than everything you add. A pad around -28 is glue. A pad at -22 is a third band.

**No holes.** Never stop everything for a beat before the second song lands. It is an old trick, it sounds like a mistake here, and the beat never stops.

The `natural` checks look for all of this: gaps, sudden changes of tone, bars that come round too often, and synths that are too loud.

## When the songs already fit: a bridge

Before you build any crossing, ask what these two songs already share. Print both maps and compare.

- **One scale.** If every chord of both songs comes from the same seven notes, nothing has to be moved or tuned. C minor and Eb major are the same scale. So are Bb major and G minor.
- **A chord that leans.** Look at the last chord of the first song and the first chord of the second. If the second lies a fifth below the first (Eb, then Ab), the first song's ending is already the question and the second song's opening is the answer.
- **Music without words.** Many songs open or close with a passage of their own where nobody sings: an intro, a solo, an outro. Two of those, back to back, are a crossing that the bands recorded themselves.

When you find all three, do not build a cross scene. Play the first song to its real end with `ring`, and play the second song's wordless opening as a scene of its own, marked `crossing: true` so the checks treat it as the crossing:

```yaml
- play: first
  bars: [start, 164]
  ring: 4
  layers:
    - swell: {song: second, stems: [other, bass], from: [16, 1], at: 162, for: 2, level: 0}    # it breathes in under the last chord

- play: second
  name: the bridge
  crossing: true
  bars: [16, 28]
  voice: off
  layers:
    - choir: {song: first, stem: other, from: [162, 1.4], for: 3, level: [[0, -22], [3, -34]]}  # the last chord stays in the air
```

No loops, no pads, no drums that were not there. Then add one touch, not five: a signature sound of the first song answering once on a chord both songs own, with a `swell` before it.

This is also the answer when someone says all your crossings sound alike. The recipe is the same every time. What two songs share never is.

## Two different feels: let the pulse stay

Say one song runs at 93 with a straight beat and the other at 62 with a rolling one. That is too far to bend. But 93 is one and a half times 62, so their quick notes are exactly equally fast. Do not slow anything down:

1. Bend the first song a little until the quick notes match (90 to 93).
2. Cross in two scenes. The first one runs in the first song's feel. The second one runs in the second song's tempo.
3. In the second scene, keep the first song's hats and music going with `pace: 1.5`. Three of its beats now pass in two of the new ones.

The hats never change. Only the place where you nod your head does. Half and double time work the same way with `pace: 2` and `pace: 0.5`.

## Before it starts: leave while it is strong

The most common mistake happens before the crossing. The first song winds down, its drums stop, its highs fade, and for half a minute nothing carries you. Then the crossing has to start from nothing.

Two ways out:

- End the first song at its last strong bar, or
- keep the quiet ending, and let the song's own beat roll on underneath with the new synths opening up. This is what `--full` drafts for you.

Do not muffle that beat to make it fit. A drum loop behind a low filter is exactly what "dull" sounds like. The `energy` checks look for this in the 45 seconds before every crossing.

## After it ends: don't switch off the light

The same thing can happen on the other side. The crossing is bright, and then the second song starts with a dark verse that has no hats. It isn't wrong, but after all that light it feels like a door closing. Let the first song's hats run on, thin and quiet (`highpass: 5000`, around -5), until the second song brings its own. Some songs never do. Their beat is all kick and bass, up to 25 dB darker than the song before. Then let the hats and the bright synths walk 6 to 8 bars into the new song and fade there. Do not paint over the whole song to keep it bright. Dark may be exactly why people love it.

The synths need the same care. If the crossing ends with the pad's filter wide open, start the next pad just as open and close it over the first 8 bars, inside the song.

Pads and arps that carry on from the crossing need `fade_in: 0.05`. Without it they start again from nothing, and you hear a small dip right on the seam. The checks mention it when the highs fall by more than 6 dB.

## The bass

Two basses at once is mud, so one leaves when the other arrives. If the first song's bass slides between notes, hand over early, within the first four bars. A sliding bass sounds great under its own song and sour under anyone else's chords.

## The handover

Think of five things that change hands. Never move two of them in the same bar.

| when (of 32 bars) | what happens |
|---|---|
| 0 | the first song's beat, bass and synths carry on. Only the voice is gone |
| 4 | an `arp` wakes up, then the first song's tune on the lead |
| 8 | the second song's hats arrive, filtered, far away |
| 8 to 16 | the second song's synths fade in, still playing the first song's chords |
| 16 | the pivot: the key moves to the second song, and the bass with it if it hasn't yet, with a `boom`. The beat does not change here |
| 16 to 24 | the second song's tune answers. Its drums take over from the first song's |
| 24 to 31 | both tunes at once, panned apart. The first song's drums fade to nothing |
| 28 to 32 | a `swell` made from the second song's first chord, and only a hint of `riser`. A loud riser stops dead on the seam and sounds like a cut |

## Tempo

The engine moves the speed a little with every beat, and nobody notices up to about 25 percent over 32 bars. If the songs are further apart than that, one of them probably wants to be counted at half or double speed.

## Key

Write the chords for every bar.

- Same key or relatives (Am and C): use chords both songs own, and there is no pivot to hide.
- A few steps apart: the first half in the first key, the second half in the second. Find one chord for the last bar before the pivot that leans into the new key. The new key's fifth chord always works.
- Far apart: move the first song's loops and synths by one or two semitones for the last bars before the pivot, so it arrives in two steps.

Loops with `follow: true` move themselves to whatever chords you write.

## Tunes

The lead is what makes it a meeting and not a fade.

1. Find each song's hook in bars without singing: `heaven hum first 52 4`.
2. Write it down simply. Eight to twelve notes. Leave out ornaments.
3. Move it to the chords of the crossing. Long notes should be chord notes.
4. First song's tune, then the second's, then both. If both are busy, make one of them slower.

## Loops

When you do need a loop, take the beat from bars where the drums play their plainest pattern, and the music from bars with little voice in them. Give it several takes, `bars: [[16, 4], [40, 4], [56, 8]]`, and it plays them in turn. `heaven listen` suggests clean ones. The suggestion is about cleanliness. The choice is about which bars you would recognise with your eyes closed.
