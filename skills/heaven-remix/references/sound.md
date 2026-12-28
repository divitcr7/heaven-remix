# The sound

Heaven is mostly space, warmth and patience. These are starting points that have worked on real songs. Move them when the song asks for it.

## Space

Every part gets its own room, and the rooms are different sizes.

| part | reverb (`air`) | why |
|---|---|---|
| voice | -11 dB, up to -7 in an open moment | wet enough to float, dry enough to understand |
| music | -15 dB, up to -11 | fills the gaps between phrases |
| drums | -17 dB | a short room, so the beat stays firm |
| kick and bass | none | reverb down there turns to mud |

The room keeps ringing after a phrase ends. That is why the beat can carry on under a sentence that is already over.

## Warmth

The synths are raw saw waves, four slightly detuned copies per note, through a filter that opens slowly.

- `pad`: long chords. A hint is -34, a presence is -28, a wall is -23.
- `arp`: plucked notes. Keep it 2 to 4 dB below the pad. `per_beat: 2` is calm, `4` is excited.
- `open`: where the filter starts and ends. `[400, 1300]` is a glow behind a curtain, `[1200, 6500]` is a sunrise. Opening the filter lifts the music far better than turning it up.
- `pump`: how much the pad breathes with the kick. 0.4 feels alive, 0 feels like church.

Synths only play the songs' own chords. If a chord is wrong in the chart, fix the chart.

## The singer as scenery

- `echoes`: the last word of each line drifts away. Around -13.
- `halo`: the same singing an octave up and down, only as reverb. Around -13 in choruses. People notice it when it stops.
- `choir`: one held note, stretched into a cloud. Around -29. Pick a long vowel, and check it with `heaven hum` so its note fits.

## Growth

A remix that is heavenly from the first second has nowhere to go.

- Start a song almost untouched. Add about one layer per section.
- Save the brightest filter and the loudest lead for one moment per song.
- Before a big moment, take something away for two bars. Then a `boom` and everything back.
- If the person says "pushy", lower the leads and arps first, then the pad's `open`. Leave the song's own drums alone.

## References to the other song

Each song should carry a secret from the other one, long before and long after the crossing.

- A `loop` with `follow: true` plays the other song's synths on this song's chords. Around -16 it is a feeling, around -8 it is a duet.
- A `tune` with the other song's melody, moved into this key, once or twice where nobody sings.

## Loudness

The masters aim at -10.5 LUFS for the loud version and -11 for the 360 version, with peaks below -1 dB. The engine also rides quiet sections up slowly, so nobody reaches for the volume button. Going louder makes it smaller.
