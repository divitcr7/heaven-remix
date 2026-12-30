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

## Leave the bare parts bare

Some songs hit because there is almost nothing in them: a kick, a deep bass, a voice. Every loop, hat and melody you add there takes something away.

- If the song's own `music` sits more than 15 dB below its drums, that emptiness is the style. Give it a pad and room, nothing that plays notes in a rhythm of its own.
- Where the drums drop out on purpose, do not fill the hole.
- No `halo` with `shifts: [-12]` on rap. An octave down turns a voice into a monster.

## Growth

A remix that is heavenly from the first second has nowhere to go.

- Start a song almost untouched. Add about one layer per section.
- Save the brightest filter and the loudest lead for one moment per song.
- Before a big moment, take something away for two bars. Then a `boom` and everything back.
- If the person says "pushy", lower the leads and arps first, then the pad's `open`. Leave the song's own drums alone.

## The small thing they love

Sometimes a person points at two seconds and says: this. Treat it as the most important note you get.

1. **Find out what it really is.** Look at every part around that time, `other` and `bass` too. Often it is two things in a row, like a slide and the chord it lands on. Take the whole gesture.
2. **Use the recording.** Do not play it again on a synth. `phrase` lays the original sound down wherever you like: `from` is where it lives, `lead` is how much of it comes before the beat it lands on.
3. **Put it where there is room.** Between the lines of the singing, at the start of a section, at the end. `lands` takes a list of bars. Under a busy verse it is wasted.
4. **Let it cross.** If it fits the second song's key after a `shift` of a semitone or two, it becomes the thread that ties both songs together.
5. **Do not wear it out.** Two or three times in the whole remix: where it lives, once in the crossing, and perhaps one far echo at the end. A favourite sound that returns every few bars stops being a favourite. Leave the place where it lives alone.
6. **Make a sky out of it.** `choir` with `stem: other` stretches its chord into a cloud that sounds like the song, because it is the song.

## References to the other song

Each song should carry a secret from the other one, long before and long after the crossing.

- A `loop` with `follow: true` plays the other song's synths on this song's chords. Around -16 it is a feeling, around -8 it is a duet.
- A `tune` with the other song's melody, moved into this key, once or twice where nobody sings.

## Loudness

The masters aim at -10.5 LUFS for the loud version and -11 for the 360 version, with peaks below -1 dB. The engine also rides quiet sections up slowly, so nobody reaches for the volume button. Going louder makes it smaller.
