# When something is wrong

## What a check says

| check | what a listener would notice | what to change |
|---|---|---|
| energy: loudness | the air goes out of the room before the crossing | end the first song earlier, or raise the loops and pads there |
| energy: highs | it sounds as if someone put a blanket over it | remove a `lowpass`, start the arp earlier, raise the pad's `open` |
| energy: drums | the beat is gone, or buried | loop the song's own drums under that stretch, raise the drum loop, or lower a pad that covers it |
| joins: level | a jump in volume from one scene to the next | match the last bars of one scene to the first bars of the next. A drop into the second song may be up to 5 dB |
| joins: clicks | a tick at a bar line | choose a loop that starts and ends on the same chord, or add a short `fade_in` |
| natural: drops out | a hole. Everything stops for a moment | usually a file that ends in silence, or a scene that starts with a slow `fade_in`. Leave the song at its last sounding bar and give it `ring: 2` |
| natural: tone jumps | a cut | something bright or deep stops on the seam. Let it run on into the next scene and fade it there |
| natural: too often | a machine, not a band | a longer row of bars, or several takes |
| natural: synths | it sounds artificial | pads, arps and tunes down 3 dB, the songs' own music up 2 |
| natural: left empty | the music stops for a moment where a line was cut | songs often drop out under a line. Fill the bar with the singer's last word as an echo (`phrase` on `vocals` with `ghost: true` and `echo: 1`) and a `swell` of what comes next |
| voice: words on top | you can't follow the singer | lower `tune` first, then `arp`, then `pad`, during the sung bars only |
| voice: pure music | a word slips into the crossing | the music loop has singing in it. Pick other bars |
| timing | the beat stumbles | the song's `--bpm` or `--bar-at` is off, or a beat switch falls inside a loop |
| harmony | sour notes | fix the chart with `fix_chords`, or change the notes of the `tune` |
| finish | too quiet, crackling, or thin on a small speaker | usually one layer far too loud. Look for a level above -20 |

## What a person says

| they say | they usually mean | try |
|---|---|---|
| "meh", "it drags" | no change for more than 16 bars, or the energy sags | add or remove one layer at the halfway point, check the drums |
| "too pushy", "too loud" | upper mids are crowded | leads and arps down 3 dB, and `air: 1` at the top level of the story |
| "I can't feel it" | too dry, too busy | more `air` on voice and music, fewer layers |
| "it doesn't sound like the song any more" | the additions lead | bring synths down 4 dB, leave the first section untouched |
| "the change is too sudden" | two things changed in the same bar | spread the handover, see `crossing.md` |
| "it sounds artificial", "I can hear the edits" | loops, holes and synths where the songs should be | play long rows of real bars, see "Played, not pasted" in `crossing.md` |
| "what is that sound at 2:12? More of that" | they found the soul of the song | find it, bring it back with `phrase`, see `sound.md` |
| "all your transitions sound the same" | the recipe shows | start from what these two songs share, see "When the songs already fit" in `crossing.md` |
| "you used my favourite bit everywhere" | it stopped being special | two or three places in the whole remix: its own, the crossing, maybe one echo at the end |
| "it's two songs, not one" | no references | give each song a `loop` with `follow` and a `tune` from the other |
| "too much rap" or "too many words" | they want the rhythm, not the text | lower `voice` for that stretch, or play the bars as a loop without vocals |
| "make it bigger" | wider and brighter, not louder | halo, bright pad, higher `open`, and take something away two bars earlier |

Change one thing at a time, and only at the moment they talked about.
