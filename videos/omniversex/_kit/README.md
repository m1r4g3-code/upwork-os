# OmniverseX production kit

Everything needed to make the next Short without regenerating anything. Built during Short 01 (Minion goggles), 2026-12-03.

## Sound effects (`sfx/`)
All generated with ElevenLabs for this channel (ours to use). The `.wav` files are peak-normalised to -1 dB. **Peak** is where the sound is loudest: place the file so its peak lands on the cut or word (start = event time - peak). Volume is what worked in the Short 01 mix (voice at -16 LUFS, master at -14).

| File | Use it for | Peak | Volume |
|---|---|---|---|
| `tvon.wav` | TV line-reveal transition (section change) | 0.01 s | 0.5 |
| `glitch.wav` | RGB-split / glitch moment, paired with `tvon` | 0.15 s | 0.55 |
| `paper.wav` | paper-crumple transition | 0.19 s | 0.85 |
| `deepwhoosh.wav` | zoom-blur transition | 0.16 s | 0.6 |
| `swish.wav` | whip pan (horizontal or vertical) | 0.04 s | 0.6 |
| `whoosh-2.mp3` | smear transition | 0.10 s | 0.5 |
| `swoosh-1.mp3` | spin transition | 0.21 s | 0.55 |
| `thud.wav` | zoom-punch cut (rapid lists) | 0.01 s | 0.5 |
| `bounce.wav` | a circle popping onto the screen, colour snapping back | 0.01 s | 0.45 |
| `uiclick.wav` | an arrow appearing | 0.01 s | 0.5 |
| `sig-2.mp3` | **channel signature sting**, in the pause after a reveal word | 0.01 s | 0.6 |
| `riser-2.mp3` | tension riser into a reveal (ends at the reveal) | 1.34 s | 0.3 |
| `scratch-1.mp3` | record scratch, comic stop ("Nope.") | 0.07 s | 0.6 |
| `impact.wav` | big impact with debris (pairs with an impact shake) | 0.11 s | 0.55 |
| `impact-1.mp3` | sub-bass drop under the payoff word | 0.70 s | 0.6 |
| `crack-1.mp3` | glass crack | 0.02 s | 0.8 |
| `boom-2.mp3` | opening hit at 0:00 | 0.01 s | 0.55 |
| `roar.wav` | cartoon dinosaur roar | 0.13 s | 0.4 |
| `fire.wav` | fire burst | 0.12 s | 0.45 |
| `drone.wav` | low dark drone under a grayscale / lonely moment | 0.6 s | 0.32 |
| `creep.wav` | eerie reversed swell for a creepy grayscale beat | 0.9 s | 0.45 |
| `ding.wav` | lightbulb "idea" moment | 0.01 s | 0.5 |
| `click-1.mp3` + `bell-1.mp3` | subscribe pop-up: click on the button, click on the bell, bell ring | 0.22 / 0.01 s | 1.0 |
| `whoosh-1.mp3`, `pop-1.mp3`, `glitch-2.mp3` | spares | | |

**Rules that came from measuring Hidden Pixel and editor guides:** one sound family per transition type (never the same whoosh everywhere); sound matches the movement; pops and clicks for graphics; glitch with RGB split; riser then impact for reveals; stings go in the breathing pauses after reveal words. Keep key-word zoom pulses rare (3 to 4 a video, no ticks: more felt odd).

## Music (`music/`)
`warm-nights-slowed-reverb.wav`: "Warm Nights (Slowed + Reverb)", supplied by Emmanuel. Start at 38.4 s (the fuller section). Mix volume 0.255 (about 3.5 dB above the old bed). A commercial track: expect a Content ID claim; use YouTube Audio Library music on videos meant to earn.

## Voice
Narrator: ElevenLabs **Liam** (`TX3LPaxmHKxFdv7VOQHJ`), multilingual v2, stability 0.4, similarity 0.8, style 0.35, speed 1.1 (hook 1.2).
Tools: `01-minion-goggles/voice/gen_vo.py` (3 to 9 takes per beat, keeps the take closest to the hit profile, trims pauses), `add_pauses.py` (0.35 s breathing room after reveal words). Target profile from 10 hits: pitch movement ~5.3 semitones, range ~13, ~200 wpm, hook ~10% faster.

## Edit pipeline (copy `02-minion-real-reason/` for a new video: it has the fixed opening_hp.py that streams frames and never trims the ending)
1. `shots.json`: shot list (source, in point, speed, the script line it covers).
2. `voice/gen_vo.py`, then `voice/add_pauses.py`.
3. `retime.py`: shots timed to the words.
4. `cut.py <sources_dir>`: 9:16 clips, blurred background, audio removed.
5. `edit/build.py`: HyperFrames composition (grade, transitions, overlays, captions, effects). Effects: TV line reveal, paper crumple, zoom blur, whips, smear, spin, punch, flash, RGB split (SVG filter), damped impact shake, grayscale + vignette, key-word zoom pulse. GSAP is bundled (`edit/assets/gsap.min.js`) so renders work offline.
6. `audio/mix.py`: voice + music + sound design, master -14 LUFS.
7. `npx hyperframes render --workers 1`.

## Source footage (`sources/minions/`)
`minions2015-history-of-minions.mp4`, `dm2-purple-minion-attacks.mp4`, `dm1-grus-lab-inventions.mp4` (720p).

## Research (`research/`)
- `cartoon-theory-shorts-18ch.tsv`: 1,951 Shorts from 18 channels, scored against each channel's median.
- `longform-story-channels-7ch.tsv`: 349 long-form videos from 7 story channels.
- `voice-profiles-hits-vs-flops.jsonl`: narrator measurements, 10 hits and 8 flops.
- `hiddenpixel-bulldog-visual-fx.json`: every visual effect in Hidden Pixel's "Sonic bulldog" Short with timestamps.
- Extracted Hidden Pixel sound effects (reference only, not for reuse): `outputs/assets/sfx-library/hp-bulldog/`.

## Analysis tools (`scripts/yt/`)
`niche_outliers.py` (channel scan), `short_dissect.py` (one-video teardown), `voice_profile.py`, `edit_profile.py` (transition + sound density), `sfx_extract.py` (pull effects from a music+effects stem; run Demucs first), `fx_detect.py` (visual effects frame by frame).
