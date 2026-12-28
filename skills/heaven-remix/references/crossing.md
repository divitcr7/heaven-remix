# The crossing

This is the minute people will remember. It is pure music: both beats, both tunes, no words.

## Length

24 to 32 bars, 45 to 60 seconds. Under 16 bars it is a DJ transition. Over 40 it is a third song.

## Before it starts: leave while it is strong

The most common mistake happens before the crossing. The first song winds down, its drums stop, its highs fade, and for half a minute nothing carries you. Then the crossing has to start from nothing.

Two ways out:

- End the first song at its last strong bar, or
- keep the quiet ending, and let the song's own beat roll on underneath with the new synths opening up. This is what `--full` drafts for you.

Do not muffle that beat to make it fit. A drum loop behind a low filter is exactly what "dull" sounds like. The `energy` checks look for this in the 45 seconds before every crossing.

## After it ends: don't switch off the light

The same thing can happen on the other side. The crossing is bright, and then the second song starts with a dark verse that has no hats. It isn't wrong, but after all that light it feels like a door closing. Let the first song's hats run on, thin and quiet (`highpass: 5000`, around -5), until the second song brings its own. The checks mention it when the highs fall by more than 6 dB.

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
| 28 to 32 | a `riser` into the second song |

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

Take the beat loop from bars where the drums play their plainest pattern, and the music loop from bars with little voice in them. `heaven listen` suggests both. The suggestion is about cleanliness. The choice is about which bars you would recognise with your eyes closed.
