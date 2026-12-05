# Short 03: Tom and Jerry's owner never had a name (script v1)

**Date:** 2026-12-05
**Status:** draft, waiting for approval

## Why this topic (measured, not guessed)
- Franchise: Tom and Jerry has the best hit rate on the reliable list. 42% of its Shorts are 3x+ hits, across 5 channels (topic_radar).
- Claim: the house owner's hidden face got a hit on **3 different channels** with no flop: Hidden Pixel 36.9x (737K, 2026-10-25), Brainrot Theory 9.0x, WackyWhiz 2.7x. Demand for the claim is proven on more than one channel, the same way "Sid is dead" hit on two.
- Our angle is new: none of them says she **never had a name**, or that the famous name came from a 1975 magazine article. It's one concrete claim that reframes a character people grew up with.
- Audience fit: Short 01's audience is mostly 25 to 44 years old and watching on TV. Tom and Jerry is their childhood.

## Title options
1. Tom and Jerry's Owner Never Had a Name 😳 (recommended: promise is concrete, and the hook says it word for word)
2. The Tom and Jerry Lady Nobody Was Allowed to See 😳
3. You Never Knew Her Name 😳 (Tom and Jerry)

## Script (126 words, target about 45 s at 175 to 180 wpm)

Tom and Jerry's owner never had a name. Not once.

Nineteen cartoons, from 1940 to 1952, and nobody on screen ever calls her anything. The studio's own papers just said "the maid."

And we barely saw her. Every shot stops at her shoulders. Slippers, apron, a broom. That's it.

Her face? One cartoon. Saturday Evening Puss, 1950. A few frames... then gone.

So where did "Mammy Two Shoes" come from? An animator wrote it in a 1975 magazine article. He'd borrowed it from an old Disney model sheet, and later he apologized for it.

Then the TV versions drew a different woman right over her. New body. New voice.

So the most famous lady in Tom and Jerry... is the one we never really got to see.

## Structure check against the measured rules
- First 10 words state the title's promise: yes ("Tom and Jerry's owner never had a name").
- One claim, proved by 3 specifics: 19 cartoons with no name, face shown in only one short, name invented in 1975.
- Ends on the conclusion line: yes.
- Length: 126 words, inside the 120 to 140 range.
- No CTA in the script, same as the Short 02 test. Revisit after Short 02's 24 h data.
- Race context: kept to one factual line ("drew a different woman right over her"). Competitor flops show that taboo-heavy framing hurts, so we don't build the video on it.

## Fact sources (verified 2026-12-05)
- Wikipedia, "Mammy Two Shoes":
  - 19 cartoons, Puss Gets the Boot (1940) to Push-Button Kitty (1952).
  - The name was never used in any cartoon; studio materials say "the maid" or "the housekeeper".
  - Mark Kausler's 1975 Film Comment article gave the name, which came from a Disney Silly Symphony model sheet; he later recanted and apologised.
  - In the 1960s, Chuck Jones's studio rotoscoped her out, replacing her with a white woman voiced by June Foray.
  - In the 1990s, Thea Vidale redubbed her.
- Wikipedia, "Saturday Evening Puss": the only Tom and Jerry short that shows her face on screen, and only briefly.
- Careful: the Mammy page also says her head is "rarely seen" in Part Time Pal, A Mouse in the House and Mouse Cleaning. That is why the script says "her **face**: one cartoon", not "her head".

## CTA plan (decided 2026-12-05)
- Nothing spoken. A silent subscribe animation (button + bell, `click-1` + `bell-1` sfx at low volume) in the last ~2 s, over the final line, while the frame holds on her face.
- Pinned comment as the second ask.
- Test 3 of the CTA series: 01 spoken mid-video / 02 none / 03 silent at the end. Compare retention around the end and subs per 1K views.

## Footage (cut 2026-12-05, rough cut 50.1 s, 19 shots, `shots.json`, `src/`)
Sources are in `_kit/sources/tomjerry/`, all 720p:
- `sep` is Saturday Evening Puss (1950).
- `mc` is Mouse Cleaning (1948).
- `ptp` is Part Time Pal (1947).
- `cmp` is CaptainJZH's 1950 vs 1966 side-by-side.

**The face frame:** `sep` at **133.23 to 133.30 s** (2:13.23), as she sprints home toward the camera. It is 3 frames, about 0.1 s. Every other moment she's on screen is cut off at the shoulders, so "a few frames" is literally true.

Shot list:
- **Hook (A1, A2):** sep 139.6. She throws Tom out of the door; only her arm and dress are in frame.
- **No name (B1 to B3):** mc 128, the walk in the red coat; ptp 157.6, nightgown, broom and Tom; sep 114.6, the phone at the bridge club.
- **Shoulders (C1 to C3):** sep 152.3, the walk; sep 155.6, at the dresser; ptp 163.4, slippers on the stairs.
- **Face (D1 to D3):** sep 130.4, cards flying and the empty street; sep 132.0 at 0.55x, her running toward us; sep 133.15 at 0.12x, the face frames, then the shoe hits the lens ("then gone").
- **Name origin (E1 to E4):**
  - E1: sep 153.6, red shoes.
  - E2 and E3: cmp 1950 panel only (`panel: left`), at 26 and 42.
  - E4: sep 125, the bridge table.
  - Edit overlays: "Film Comment, 1975" and "Disney model sheet, 1935".
- **Erased (F1, F2):** cmp stacked, 1950 on top and the 1966 TV redraw below (`panel: stack`), at 10.5 (phone) and 56.0 (bridge game vs dancing). Add "1950" and "1966 TV" tags in the edit.
- **Payoff (G1, G2):** sep 131.3 at 0.5x, the street; then a hold on the face frames (133.21 at 0.02x) under the last line and the silent subscribe animation.

Notes for the edit:
- Her face sits at the top edge of the picture band, so add a slow punch-in toward the face on D3 and G2. A circle on the face at D3 fits the "few frames" line.
- `mammy-differences.mp4` has an XRecorder watermark. Don't use it.
- Retime the shots to the real voice with `retime.py` once `voice/words.json` exists. The current timings are estimates at 178 wpm.
