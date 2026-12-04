# What separates hit scripts from flop scripts (measured 2026-12-04/05)

## Method
- Source: the 1,951-Short niche set (`cartoon-theory-shorts-18ch.tsv`, 18 channels, outlier score = views / channel median).
- `scripts/yt/script_corpus.py`: for each channel, the 6 highest and 6 lowest Shorts, with captions (YouTube auto subs, word timed), duration, upload time, likes and comments. 198 Shorts, 152 with captions. Hidden Pixel, Wentworth, Icycol and Pop Culture Brain had no auto captions.
- **Age trap found and fixed:** in 13 of 17 channels the "flops" were younger (many 2 to 26 days old, so still accumulating views). All conclusions below use only Shorts **at least 30 days old**: 118 Shorts, 11 channels with both groups.
- Every comparison is paired inside a channel: (hit median minus flop median) per channel, then how many channels agree. That cancels channel size, voice and edit style.
- `scripts/yt/script_stats.py` gives the numbers. All 143 transcripts were also read in full (`texts.md` in the data folder, outside the repo).
- `scripts/yt/topic_radar.py` gives franchise hit rates across channels.

## Findings, strongest first

| Finding | Hits | Flops | Channels agreeing | Confidence |
|---|---|---|---|---|
| Topic is a classic, childhood-scale franchise | 60% | 26% | 8 of 11 | strong |
| Longer Shorts | 51 s median | 37 s | 9 of 11 | strong |
| More words | 129 | 98 | 9 of 11 | strong |
| Hook (first 10 words) repeats what the title promises | 25% of title words | 5% | 8 of 11 | medium |
| Slower narration | 176 wpm | 185 wpm | 7 of 11 | weak |
| Has a CTA | same | same | 2 of 11 | none: the same CTA appears in hits and flops |
| Upload hour (UTC) | 16 | 16.5 | 6 of 11 | none |
| Questions, "you", numbers, emoji, caps word in title | no difference | | | none |
| Likes and comments per view | lower on hits in 13 of 13 | | | effect of reach (colder viewers), not a cause |

## What reading the 143 scripts showed
1. **Each channel uses one template for hits and flops alike.** Brainrot Theory: "Have you ever wondered..." + "Before I reveal..., hit like and subscribe, or X might appear in your room tonight" in every video. Spooky Screeny: "Did you know... Here's the thing... And there's more... So this means..." in every video. Max Volt, WackyWhiz and Easter Eggs Vault have fixed templates too. **The template does not decide views. What gets put into it does.**
2. **Hits make ONE concrete, shocking claim about a character people grew up with,** then prove it with 2 or 3 specific scenes that converge on it.
   - "Sid is dead after Toy Story 3" (588x, Spooky Screeny; 44.7x, Max Volt): two channels hit with the same claim.
   - "Cinderella was the mastermind" (176x), "Edna Mode is a super" (34x), "The Grinch was the sole survivor of genocide" (56x), "Cubone is a Charmander" (27x), "Minions never take off their goggles" (29.5x).
   - Film Frame's craft variant: "To make Emily smile, animators put a metal key in her ear" (294x), "Coraline's sweater took 2 weeks to knit, 14 of them" (285x). Awe plus hard numbers about a classic film.
3. **Flops on the same channels:**
   - lists of scattered details ("4 hidden clues", "every time the cat helped", "these crazy details");
   - niche, recent or news subjects (Teen Titans, Hoppers, the Odyssey premiere, Doomsday hype, Zootopia 3 rumours, Stranger Things finale theories);
   - off-format essays (bullet train, "brainrot is destroying us", "what to do if your microwave runs for mayor");
   - claims that are soft or too taboo (Grinch incest).
4. **Hits end on the conclusion line:** "Maybe she's a super herself.", "It all makes sense now.", "...Coco secretly showed him performing in the afterlife." Flops trail off ("Why?", "This is the coolest connection ever.", "Comment your theory.").
5. **A franchise alone is not enough** (topic_radar):
   - Toy Story hits at the base rate (22%), Minions 26%.
   - Most reliable across many channels: Ice Age (30% hits, 5% flops, 7 channels, median 2.05x), Coraline and Mario (36%, 8 channels), Tom and Jerry (42%, 5 channels), Pokemon (56%, but only 3 channels).
   - Traps: Teen Titans (3% hits), Shrek (42% flops), SpongeBob (30% flops).

## Rules for our scripts (replace guesses in the kit)
- Topic: classic franchise from the reliable list **and** one claim that reframes a loved character (died, secretly X, was the real villain, the real reason). No lists, no news, no recent releases.
- Hook: the first 10 words say the title's promise in plain words.
- Body: 2 or 3 specific scenes (timestamps noted) that point at the one claim.
- Length: 45 to 55 s, 120 to 140 words. Pace about 175 to 185 wpm. Our Short 01 and 02 ran at about 199, faster than the hits.
- End on the conclusion sentence itself.
- CTA and publish hour: no measurable effect in competitors. Our own A/B (Short 02, no CTA) decides.

## Still unknown (how to measure next)
- Whether the payoff answering the title matters for retention: needs our own retention curves (yt_analytics.py), not competitor views.
- Swipe-away share (Studio "viewed vs swiped away"): the API has engagedViews vs views. Added to yt_analytics.py; check it once the API has data.
- The 4 caption-less channels (incl. Hidden Pixel): need Whisper transcription of the audio (short_dissect.py) to include them.
